"""Unit tests for callback chaining helpers."""

import asyncio

import pytest

from temporal_adk.workflows.base import _chain_run_all, _chain_short_circuit


class TestChainShortCircuit:
    @pytest.mark.asyncio
    async def test_first_non_none_wins(self):
        async def cb1(*args, **kwargs):
            return None

        async def cb2(*args, **kwargs):
            return "winner"

        async def cb3(*args, **kwargs):
            return "should not reach"

        chained = _chain_short_circuit([cb1, cb2, cb3])
        result = await chained()
        assert result == "winner"

    @pytest.mark.asyncio
    async def test_all_none_returns_none(self):
        async def cb1(*args, **kwargs):
            return None

        async def cb2(*args, **kwargs):
            return None

        chained = _chain_short_circuit([cb1, cb2])
        result = await chained()
        assert result is None

    @pytest.mark.asyncio
    async def test_passes_args_through(self):
        received = {}

        async def cb(tool, args, tool_context):
            received["tool"] = tool
            received["args"] = args
            return {"blocked": True}

        chained = _chain_short_circuit([cb])
        result = await chained("my_tool", {"city": "Tokyo"}, "ctx")
        assert result == {"blocked": True}
        assert received["tool"] == "my_tool"
        assert received["args"] == {"city": "Tokyo"}

    @pytest.mark.asyncio
    async def test_single_callback(self):
        async def cb(*args, **kwargs):
            return "only"

        chained = _chain_short_circuit([cb])
        assert await chained() == "only"


class TestChainRunAll:
    @pytest.mark.asyncio
    async def test_all_callbacks_run(self):
        call_order = []

        async def cb1(*args, **kwargs):
            call_order.append(1)
            return None

        async def cb2(*args, **kwargs):
            call_order.append(2)
            return "second"

        async def cb3(*args, **kwargs):
            call_order.append(3)
            return "third"

        chained = _chain_run_all([cb1, cb2, cb3])
        result = await chained()
        assert call_order == [1, 2, 3]
        assert result == "third"  # last non-None wins

    @pytest.mark.asyncio
    async def test_all_none_returns_none(self):
        async def cb1(*args, **kwargs):
            return None

        async def cb2(*args, **kwargs):
            return None

        chained = _chain_run_all([cb1, cb2])
        result = await chained()
        assert result is None

    @pytest.mark.asyncio
    async def test_passes_kwargs(self):
        received = {}

        async def cb(**kwargs):
            received.update(kwargs)
            return None

        chained = _chain_run_all([cb])
        await chained(callback_context="ctx", llm_response="resp")
        assert received["callback_context"] == "ctx"
        assert received["llm_response"] == "resp"

    @pytest.mark.asyncio
    async def test_middle_non_none_is_overridden_by_later(self):
        async def cb1(*args, **kwargs):
            return "first"

        async def cb2(*args, **kwargs):
            return None

        async def cb3(*args, **kwargs):
            return "last"

        chained = _chain_run_all([cb1, cb2, cb3])
        result = await chained()
        assert result == "last"
