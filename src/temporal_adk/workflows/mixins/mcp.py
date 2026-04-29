"""MCP Mixin — discover and execute tools from MCP servers.

Uses TemporalMcpToolSet (workflow side) which references a
TemporalMcpToolSetProvider registered on the worker side.
MCP tool calls are executed as Temporal Activities.
"""

from __future__ import annotations

from typing import Any

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from temporalio.contrib.google_adk_agents import TemporalMcpToolSet

    from ...models import AgentConfig


class MCPMixin:
    """Mixin: adds MCP server tools to the agent."""

    _mcp_tool_sets: list[Any]

    def _init_mcp(self) -> None:
        self._mcp_tool_sets = []

    # ── Hook consumed by AgenticWorkflowBase ─────────────────────────

    def _get_mcp_tools(self, config: AgentConfig) -> list[Any]:
        """Create TemporalMcpToolSet instances from config.

        Each MCPServerConfig.name must match a TemporalMcpToolSetProvider
        registered in the Worker's GoogleAdkPlugin.
        """
        tools: list[Any] = []
        for mcp_cfg in config.mcp_servers or []:
            tool_set = TemporalMcpToolSet(mcp_cfg.name)
            tools.append(tool_set)
            self._mcp_tool_sets.append(tool_set)
        return tools

    # ── Query ────────────────────────────────────────────────────────

    @workflow.query
    def mcp_servers(self) -> list[str]:
        return [str(ts) for ts in self._mcp_tool_sets]
