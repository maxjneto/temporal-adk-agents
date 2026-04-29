"""Example tools — @activity.defn functions wrapped with activity_tool.

This is the extension point. Users add their own tools here following
the same pattern: define an activity, wrap it with activity_tool.

NOTE: Do NOT use ``from __future__ import annotations`` in this module.
ADK introspects function signatures at runtime and deferred annotations
(PEP 563) cause a KeyError when it tries to resolve parameter names.
"""

import ast
import operator
from datetime import timedelta

from temporalio import activity
from temporalio.common import RetryPolicy
from temporalio.contrib.google_adk_agents.workflow import activity_tool

# ── Activity Definitions ─────────────────────────────────────────────


@activity.defn
async def get_weather(city: str) -> str:
    """Get current weather for a city (mock implementation)."""
    return f"72°F and sunny in {city}"


@activity.defn
async def search_web(query: str) -> str:
    """Search the web for information (mock implementation)."""
    return f'Search results for "{query}": [Mock result 1] [Mock result 2] [Mock result 3]'


@activity.defn
async def calculate(expression: str) -> str:
    """Evaluate a simple math expression safely (no eval)."""
    ops = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: operator.pow,
        ast.Mod: operator.mod,
    }

    def _eval_node(node: ast.expr) -> float:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in ops:
            return ops[type(node.op)](_eval_node(node.left), _eval_node(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -_eval_node(node.operand)
        raise ValueError(f"Unsupported expression node: {ast.dump(node)}")

    try:
        tree = ast.parse(expression, mode="eval")
        result = _eval_node(tree.body)
        return str(result)
    except Exception as e:
        return f"Error evaluating '{expression}': {e}"


# ── Tool Wrappers (ADK-compatible, Activity-backed) ─────────────────

weather_tool = activity_tool(
    get_weather,
    start_to_close_timeout=timedelta(seconds=30),
    retry_policy=RetryPolicy(maximum_attempts=3),
)

search_web_tool = activity_tool(
    search_web,
    start_to_close_timeout=timedelta(seconds=30),
    retry_policy=RetryPolicy(maximum_attempts=3),
)

calculate_tool = activity_tool(
    calculate,
    start_to_close_timeout=timedelta(seconds=10),
    retry_policy=RetryPolicy(maximum_attempts=2),
)

# All available tools — used by AgenticWorkflowBase._get_tools()
ALL_TOOLS = {
    "get_weather": weather_tool,
    "search_web": search_web_tool,
    "calculate": calculate_tool,
}

# All activity functions — registered in the Worker
ALL_ACTIVITIES = [get_weather, search_web, calculate]
