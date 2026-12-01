#!/usr/bin/env python
"""
Standalone MCP server runner for stdio transport.

The Claude Agent SDK's in-process MCP servers have a known race condition
(GitHub issue #176, #266). This module provides a workaround by running
MCP servers as external stdio processes that the CLI spawns.

Usage (from ClaudeAgentOptions):
    options = ClaudeAgentOptions(
        mcp_servers=get_stdio_mcp_configs()
    )

Each server is launched as:
    python -m agenticcre.mcp.server_runner <server_name>

where server_name is one of: prediction, optimization, analysis, discovery,
synthesis, mammalian
"""

import sys
import os

# Ensure the src directory is importable
_src_dir = os.path.join(os.path.dirname(__file__), "..", "..")
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)


def get_stdio_mcp_configs(python_path: str = None) -> dict:
    """
    Get MCP server configs as stdio processes for ClaudeAgentOptions.

    Returns dict of server configs in the format:
    {
        "prediction": {"command": "python", "args": ["-m", "agenticcre.mcp.server_runner", "prediction"]},
        ...
    }

    Args:
        python_path: Path to python executable. Defaults to sys.executable.

    Returns:
        Dict of server name -> stdio MCP config
    """
    python = python_path or sys.executable
    module = "agenticcre.mcp.server_runner"

    # Get the src directory for PYTHONPATH
    src_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

    # Build env: start from full parent env so PATH, ANTHROPIC_API_KEY,
    # AGENTICCRE_EXECUTION_MODE, AGENTICCRE_SLURM_OUTPUT_DIR, etc. are all
    # inherited.  Then override PYTHONPATH so the subprocess uses this
    # worktree's source, not a stale installed copy.
    env = dict(os.environ)
    env["PYTHONPATH"] = src_dir

    servers = {}
    for name in ["prediction", "optimization", "analysis", "discovery", "synthesis", "mammalian"]:
        servers[name] = {
            "command": python,
            "args": ["-m", module, name],
            "env": env,
        }

    return servers


def run_server(server_name: str):
    """Run a specific MCP server on stdio."""
    import asyncio
    from contextlib import redirect_stdout
    from mcp.server.stdio import stdio_server

    if server_name == "prediction":
        from agenticcre.mcp.prediction_server import create_prediction_server
        config = create_prediction_server()
    elif server_name == "optimization":
        from agenticcre.mcp.optimization_server import create_optimization_server
        config = create_optimization_server()
    elif server_name == "analysis":
        from agenticcre.mcp.analysis_server import create_analysis_server
        config = create_analysis_server()
    elif server_name == "discovery":
        from agenticcre.mcp.discovery_server import create_discovery_server
        config = create_discovery_server()
    elif server_name == "synthesis":
        from agenticcre.mcp.synthesis_server import create_synthesis_server
        config = create_synthesis_server()
    elif server_name == "mammalian":
        from agenticcre.mcp.mammalian_server import create_mammalian_server
        config = create_mammalian_server()
    else:
        print(f"Unknown server: {server_name}", file=sys.stderr)
        sys.exit(1)

    # The config is a dict with 'instance' being the mcp.Server object
    server = config["instance"]

    async def main():
        async with stdio_server() as (read_stream, write_stream):
            # The transport now owns its stdout stream. Scientific functions
            # print progress from worker threads; send it to the process log
            # so every line on the protocol stream remains a JSON-RPC message.
            with redirect_stdout(sys.stderr):
                await server.run(read_stream, write_stream, server.create_initialization_options())

    asyncio.run(main())


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(f"Usage: python -m agenticcre.mcp.server_runner <server_name>", file=sys.stderr)
        print(
            "  server_name: prediction | optimization | analysis | discovery | synthesis | mammalian",
            file=sys.stderr,
        )
        sys.exit(1)

    run_server(sys.argv[1])
