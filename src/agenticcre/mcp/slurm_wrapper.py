"""
Async SLURM routing wrapper for MCP tool handlers.

Wraps the existing synchronous ExecutionRouter in asyncio.to_thread()
so MCP tool handlers can await GPU-bound tool calls without blocking
the event loop.

Usage:
    from agenticcre.mcp.slurm_wrapper import execute_with_slurm, execute_direct

    # GPU tools: route through SLURM on login nodes
    result = await execute_with_slurm("decima_optimize", {"target_celltype": "myotome"})

    # CPU tools: always run directly
    result = await execute_direct(decima_list_celltypes, timepoint="16hpf")
"""

import asyncio
from typing import Any, Callable, Dict, Optional

from agenticcre.sdk.execution import ExecutionMode, ExecutionRouter

# Lazily initialized singleton router
_router: Optional[ExecutionRouter] = None


def get_router() -> ExecutionRouter:
    """Get or create the global ExecutionRouter singleton."""
    global _router
    if _router is None:
        _router = ExecutionRouter(mode=ExecutionMode.AUTO)
    return _router


async def execute_with_slurm(tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
    """
    Execute a tool call through the ExecutionRouter (SLURM-aware).

    On login nodes, GPU-eligible tools are submitted as SLURM jobs.
    On compute nodes (or for CPU-only tools), runs directly.

    Args:
        tool_name: Name of the tool to execute
        tool_input: Input parameters for the tool

    Returns:
        Tool execution result dict
    """
    router = get_router()
    return await asyncio.to_thread(router.execute, tool_name, tool_input)


async def execute_direct(func: Callable, **kwargs) -> Dict[str, Any]:
    """
    Execute a tool function directly in a thread (no SLURM routing).

    Use for CPU-only tools that should always run locally.

    Args:
        func: Tool function to call
        **kwargs: Arguments to pass to the function

    Returns:
        Tool result dict
    """
    return await asyncio.to_thread(func, **kwargs)
