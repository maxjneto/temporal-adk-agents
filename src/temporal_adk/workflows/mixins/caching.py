"""Caching Mixin — avoid redundant LLM and tool calls.

Uses before-callbacks to check a cache and after-callbacks to store
results. Cache keys are derived from input text (LLM) or
tool name + arguments (tools).
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from google.adk.models import LlmResponse
    from google.genai import types

    from ...models import CacheStats


class CachingMixin:
    """Mixin: caches LLM and tool call results to avoid redundant execution."""

    _cache_llm: dict[str, Any]
    _cache_tool: dict[str, str]
    _cache_hits: int
    _cache_misses: int
    _cache_last_llm_key: str

    def _init_caching(self) -> None:
        self._cache_llm = {}
        self._cache_tool = {}
        self._cache_hits = 0
        self._cache_misses = 0
        self._cache_last_llm_key = ""

    # ── Query ────────────────────────────────────────────────────────

    @workflow.query
    def get_cache_stats(self) -> CacheStats:
        return CacheStats(
            hits=self._cache_hits,
            misses=self._cache_misses,
            entries=len(self._cache_llm) + len(self._cache_tool),
        )

    # ── LLM Caching ─────────────────────────────────────────────────

    def _get_before_model_callback(self, config: Any) -> Any:
        wf_self = self

        async def _before_model(
            callback_context: Any, llm_request: Any
        ) -> LlmResponse | None:
            cache_key = _llm_cache_key(llm_request)
            wf_self._cache_last_llm_key = cache_key
            cached = wf_self._cache_llm.get(cache_key)
            if cached is not None:
                wf_self._cache_hits += 1
                return LlmResponse(
                    content=types.Content(
                        role="model",
                        parts=[types.Part.from_text(text=cached)],
                    )
                )
            wf_self._cache_misses += 1
            return None  # proceed with actual call

        return _before_model

    def _get_after_model_callback(self, config: Any) -> Any:
        wf_self = self

        async def _after_model(
            callback_context: Any, llm_response: Any
        ) -> None:
            cache_key = wf_self._cache_last_llm_key
            if not cache_key:
                return None
            content = getattr(llm_response, "content", None)
            if content is None:
                return None
            text_parts: list[str] = []
            parts = getattr(content, "parts", None) or []
            for part in parts:
                t = getattr(part, "text", None)
                if t:
                    text_parts.append(t)
            if text_parts:
                wf_self._cache_llm[cache_key] = " ".join(text_parts)
            return None

        return _after_model

    def _get_before_tool_callback(self, config: Any) -> Any:
        wf_self = self

        async def _before_tool(
            tool: Any,
            args: dict[str, Any],
            tool_context: Any,
        ) -> dict[str, Any] | None:
            cache_key = _tool_cache_key(tool.name, args)
            cached = wf_self._cache_tool.get(cache_key)
            if cached is not None:
                wf_self._cache_hits += 1
                return {"result": cached}
            wf_self._cache_misses += 1
            return None

        return _before_tool


# ── Cache key helpers ────────────────────────────────────────────────


def _llm_cache_key(llm_request: Any) -> str:
    """Generate a deterministic cache key from an LLM request."""
    text_parts: list[str] = []
    contents = getattr(llm_request, "contents", None) or []
    for content in contents:
        parts = getattr(content, "parts", None) or []
        for part in parts:
            t = getattr(part, "text", None)
            if t:
                text_parts.append(t)
    raw = " ".join(text_parts)
    return hashlib.sha256(raw.encode()).hexdigest()


def _tool_cache_key(tool_name: str, args: dict[str, Any]) -> str:
    """Generate a deterministic cache key from tool name + args."""
    raw = f"{tool_name}:{json.dumps(args, sort_keys=True, default=str)}"
    return hashlib.sha256(raw.encode()).hexdigest()
