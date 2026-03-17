"""
Async SLURM routing wrapper for MCP tool handlers.

Wraps the existing synchronous ExecutionRouter in asyncio.to_thread()
so MCP tool handlers can await GPU-bound tool calls without blocking
the event loop.

All GPU optimization tools are always submitted as SLURM jobs, even from
compute nodes. This ensures a clean single-process, single-model environment
matching baseline behavior — no competition for GPU memory between the MCP
server subprocess and the optimization process.

Usage:
    from agenticcre.mcp.slurm_wrapper import execute_with_slurm, execute_direct

    # GPU tools: always submit as SLURM job
    result = await execute_with_slurm("decima_optimize", {"target_celltype": "myotome"})

    # CPU tools: always run directly
    result = await execute_direct(decima_list_celltypes, timepoint="16hpf")
"""

import asyncio
import os
from typing import Any, Callable, Dict, Optional

from agenticcre.sdk.execution import ExecutionMode, ExecutionRouter

# Lazily initialized singleton router — SLURM mode ensures optimization tools
# always get submitted as SLURM jobs, producing a clean single-process environment
# with only one model copy (matching baseline speed of ~50s/iter).
#
# Override with AGENTICCRE_EXECUTION_MODE=direct to run GPU tools in-process
# (useful when the MCP server is already running on a GPU compute node).
_router: Optional[ExecutionRouter] = None


def get_router() -> ExecutionRouter:
    """Get or create the global ExecutionRouter singleton.

    Default mode is SLURM. Override via AGENTICCRE_EXECUTION_MODE env var
    ("slurm", "direct", "auto").
    """
    global _router
    if _router is None:
        mode_str = os.environ.get("AGENTICCRE_EXECUTION_MODE", "slurm").lower()
        mode = ExecutionMode(mode_str)
        _router = ExecutionRouter(mode=mode)
    return _router


async def execute_with_slurm(tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
    """
    Execute a tool call through the ExecutionRouter (always SLURM).

    GPU-eligible tools are always submitted as SLURM jobs, even from compute
    nodes. This avoids loading the model in the MCP server subprocess and
    ensures single-process, single-model execution for baseline-equivalent speed.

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
