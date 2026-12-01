"""
Async SLURM routing wrapper for MCP tool handlers.

Wraps the existing synchronous ExecutionRouter in asyncio.to_thread()
so MCP tool handlers can await GPU-bound tool calls without blocking
the event loop.

On login nodes: GPU tools are submitted as SLURM jobs (clean environment).
On compute nodes: GPU tools run directly in-process (GPU is already allocated).

Usage:
    from agenticcre.mcp.slurm_wrapper import execute_with_slurm, execute_direct

    # GPU tools: SLURM on login node, direct on compute node
    result = await execute_with_slurm("decima_optimize", {"target_celltype": "myotome"})

    # CPU tools: always run directly
    result = await execute_direct(decima_list_celltypes, timepoint="16hpf")
"""

import asyncio
import os
from typing import Any, Callable, Dict, Optional

from pathlib import Path

from agenticcre.sdk.execution import ExecutionMode, ExecutionRouter

# Lazily initialized singleton router — AUTO mode routes to SLURM on login nodes
# and runs directly on compute nodes (GPU already allocated by SLURM).
#
# Override via AGENTICCRE_EXECUTION_MODE env var ("slurm", "direct", "auto").
# Set AGENTICCRE_SLURM_OUTPUT_DIR to a shared NFS path when coordinator and
# GPU nodes are on different hosts (/tmp is node-local and inaccessible).
_router: Optional[ExecutionRouter] = None


def get_router() -> ExecutionRouter:
    """Get or create the global ExecutionRouter singleton.

    Default mode is AUTO (SLURM on login nodes, direct on compute nodes).
    Override via AGENTICCRE_EXECUTION_MODE env var ("slurm", "direct", "auto").

    Belt-and-suspenders: if AGENTICCRE_EXECUTION_MODE is unset AND
    ``SLURM_JOB_ID`` is set in the environment, force DIRECT mode. This
    prevents inner-SLURM-job submission on GPU compute nodes — those
    submissions fail because the input/output JSON files live in a
    node-local ``/tmp`` that the inner job can't read. Without this guard,
    a single missed env var on the coordinator turns into a "stuck" agent
    that has to debug its own infrastructure (observed in M6.0 run
    32154063, where the agent rediscovered the libstdc++ + /tmp issues
    by reading our SLURM runner script).

    AGENTICCRE_SLURM_OUTPUT_DIR sets a shared NFS directory for SLURM job
    I/O files (input.json, output.json).  Required when the coordinator and
    GPU seed jobs run on different nodes (/tmp is node-local).
    """
    global _router
    if _router is None:
        mode_override = os.environ.get("AGENTICCRE_EXECUTION_MODE", "").lower()
        if not mode_override and os.environ.get("SLURM_JOB_ID"):
            mode_str = "direct"
            origin = "auto-detected (inside SLURM job)"
        elif mode_override:
            mode_str = mode_override
            origin = f"AGENTICCRE_EXECUTION_MODE={mode_override}"
        else:
            mode_str = "auto"
            origin = "default"

        mode = ExecutionMode(mode_str)

        output_dir_str = os.environ.get("AGENTICCRE_SLURM_OUTPUT_DIR")
        output_dir = Path(output_dir_str) if output_dir_str else None

        # Surface the routing decision so post-mortems on mis-routed runs
        # can see what the coordinator chose. We write to two places
        # because MCP servers run as subprocesses whose stderr is captured
        # by the SDK and not forwarded to the parent slurm.out:
        #   1. stderr — for live debugging when the agent is interactive
        #   2. mcp_diagnostics.log under AGENTICCRE_SLURM_OUTPUT_DIR — the
        #      durable record for post-run inspection
        import sys
        decision_line = (
            f"[ExecutionRouter] mode={mode.value} ({origin}) "
            f"output_dir={output_dir}"
        )
        print(decision_line, file=sys.stderr, flush=True)
        if output_dir is not None:
            log_diagnostic(decision_line)

        _router = ExecutionRouter(mode=mode, output_dir=output_dir)
    return _router


def log_diagnostic(message: str) -> None:
    """Append ``message`` to ``$AGENTICCRE_SLURM_OUTPUT_DIR/mcp_diagnostics.log``.

    Used by MCP server code to surface diagnostic events (routing
    decisions, env-var anomalies, fallback paths, etc.) in a place the
    user can read after the run, without depending on the SDK to forward
    MCP-server stderr to the parent slurm.out.

    Silent no-op if AGENTICCRE_SLURM_OUTPUT_DIR is unset (interactive
    use) or if the write fails (best-effort logging shouldn't crash a
    tool call).
    """
    out_dir = os.environ.get("AGENTICCRE_SLURM_OUTPUT_DIR")
    if not out_dir:
        return
    try:
        from datetime import datetime
        log_path = Path(out_dir) / "mcp_diagnostics.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().isoformat(timespec="seconds")
        with log_path.open("a") as f:
            f.write(f"[{ts}] {message}\n")
    except Exception:
        # Diagnostic logging is best-effort; never let it break a run.
        pass


async def execute_with_slurm(
    tool_name: str, tool_input: Dict[str, Any], direct_handler: Optional[Callable] = None,
) -> Dict[str, Any]:
    """
    Execute a tool call through the ExecutionRouter (AUTO routing).

    On login nodes: submits as SLURM job (clean GPU environment).
    On compute nodes: runs directly in-process (GPU already allocated).

    Args:
        tool_name: Name of the tool to execute
        tool_input: Input parameters for the tool

    Returns:
        Tool execution result dict
    """
    if tool_name in {"decima_predict", "decima_optimize", "ledidi_optimize"}:
        from agenticcre.construct.reporter_import import REPORTER_CASSETTE_ENV

        context = os.environ.get(REPORTER_CASSETTE_ENV)
        if context:
            # A scheduler may strip exported variables. Carry the same validated
            # snapshot with this job, including queued jobs started after exit.
            tool_input = {**tool_input, "_reporter_cassette": context}
    router = get_router()
    if direct_handler is None:
        return await asyncio.to_thread(router.execute, tool_name, tool_input)
    return await asyncio.to_thread(router.execute, tool_name, tool_input, direct_handler=direct_handler)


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
