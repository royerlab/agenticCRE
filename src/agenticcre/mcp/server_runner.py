#!/usr/bin/env python
"""
Standalone MCP server runner for stdio transport.

The Claude Agent SDK's in-process MCP servers have a known race condition
(GitHub issue #176, #266). This module provides a workaround by running
MCP servers as external stdio processes that the CLI spawns.

Each config carries an allowlisted environment (see MCP_ENV_ALLOWLIST) instead of
a copy of the parent environment, because the SDK serialises these configs into a
``--mcp-config <json>`` argument and argv is world-readable via ``ps`` on a shared
login node. The guarantee is about that command line, not about what a server
process can ultimately read: what a server ends up with is this env on top of
whatever the launching client passes down. Claude Code's CLI merges this ``env``
over its own environment (measured on CLI 2.1.346), while a direct ``stdio_client``
launch -- what the stdio integration tests do -- adds only the MCP SDK's
HOME/LOGNAME/PATH/SHELL/TERM/USER defaults.

A denylist would have to name every secret in advance and would fail open for the
next provider key or cluster token anyone exports; an allowlist fails closed, and
its worst case is a missing setting, which is visible and fixable rather than a
leaked credential.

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
from collections.abc import Mapping

# Ensure the src directory is importable
_src_dir = os.path.join(os.path.dirname(__file__), "..", "..")
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)


# The only variables copied into a server's config, and so into the CLI command
# line. Everything else in the parent environment is dropped from that config;
# see the module docstring for why this is an allowlist. Nothing here is a
# credential.
MCP_ENV_ALLOWLIST = (
    # Process basics, including Windows, Python and Conda settings
    "PATH", "HOME", "USER", "LOGNAME", "SHELL", "PWD", "LANG", "LC_ALL", "LC_CTYPE", "TZ", "TERM",
    "TMPDIR", "TMP", "TEMP", "SYSTEMROOT", "COMSPEC",
    "PYTHONPATH", "PYTHONHOME", "PYTHONUNBUFFERED", "PYTHONIOENCODING", "PYTHONHASHSEED",
    "VIRTUAL_ENV",
    "CONDA_EXE", "CONDA_PREFIX", "CONDA_DEFAULT_ENV", "CONDA_ENVS_PATH", "CONDA_PYTHON_EXE",
    "CONDA_SHLVL",
    # Model and dataset caches
    "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME",
    "HF_HOME", "HF_HUB_CACHE", "HUGGINGFACE_HUB_CACHE", "TORCH_HOME", "MPLCONFIGDIR",
    # Compute resources
    "CUDA_VISIBLE_DEVICES", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_MAX_THREADS",
    "TOKENIZERS_PARALLELISM",
    # MCP workers open HDF5 checkpoints on Lustre
    "HDF5_USE_FILE_LOCKING",
    # MCP client timeouts (see passthrough_env in agent.py)
    "MCP_TOOL_TIMEOUT", "MCP_TIMEOUT", "MCP_TIMEOUT_MS", "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT",
    # SLURM job context
    "SLURM_JOB_ID", "SLURM_CONF",
    # Lab-local paths and contact information. Every non-AGENTICCRE_ ``env_var``
    # declared in data_manifest.yaml belongs here, or paths.resolve silently
    # falls back inside the worker; test_manifest_env_overrides_are_allowlisted
    # pins that. ATLAS_REGISTRY_PATH is not in the manifest but is read by the
    # discovery server, where the fallback registry carries other citations.
    "DECIMA_SRC_DIR", "DECIMA_CHECKPOINT_DIR", "CODA_ARTIFACT_PATH", "BODA_PATH",
    "ZEBRAHUB_ATLAS_PATH", "ZEBRAHUB_RNA_ATLAS_PATH", "BASELINE_MHB_PATH",
    "ATLAS_REGISTRY_PATH", "NCBI_EMAIL",
    # Provider routing URL only. Credentials stay out of the config.
    "ANTHROPIC_BASE_URL",
    "TEST_MODE", "NO_COLOR",
)

# This repository owns AGENTICCRE_, so a setting added there keeps working without
# editing two lists. Of the 97 names in that namespace, all but one are paths, modes
# and numeric ceilings.
MCP_ENV_ALLOWLIST_PREFIXES = ("AGENTICCRE_",)

# That one: the namespace is ours, which does not make it harmless.
# docs/reference/llm-provider-compatibility.md has the operator export
# AGENTICCRE_GATEWAY_TOKEN, a bearer token it turns into ANTHROPIC_AUTH_TOKEN. A
# prefixed name that reads as a credential is refused, so the next one is refused
# before it exists. Plurals such as AGENTICCRE_LLM_MAX_TOKENS are settings and stay.
# A name listed in MCP_ENV_ALLOWLIST by hand is not subject to this.
MCP_ENV_PREFIX_DENY_SUFFIXES = (
    "_TOKEN", "_KEY", "_SECRET", "_PASSWORD", "_PASSWD", "_CREDENTIAL", "_CREDENTIALS",
)


def _is_allowed_env_key(key: str) -> bool:
    """True when ``key`` may be copied into a server config (and so into argv)."""
    if key in MCP_ENV_ALLOWLIST:
        return True
    return (
        key.startswith(MCP_ENV_ALLOWLIST_PREFIXES)
        and not key.endswith(MCP_ENV_PREFIX_DENY_SUFFIXES)
    )


def get_stdio_mcp_configs(
    python_path: str | None = None,
    env: Mapping[str, str] | None = None,
) -> dict:
    """
    Get MCP server configs as stdio processes for ClaudeAgentOptions.

    Returns dict of server configs in the format:
    {
        "prediction": {"command": "python", "args": ["-m", "agenticcre.mcp.server_runner", "prediction"]},
        ...
    }

    Args:
        python_path: Path to python executable. Defaults to sys.executable.
        env: Environment the caller wants the servers to see. Only the keys
            MCP_ENV_ALLOWLIST / MCP_ENV_ALLOWLIST_PREFIXES admit, less the
            credential-shaped names MCP_ENV_PREFIX_DENY_SUFFIXES refuses, are
            copied; a secret in this mapping is dropped rather than serialised
            into argv. Defaults to the parent environment.

    Returns:
        Dict of server name -> stdio MCP config
    """
    python = python_path or sys.executable
    module = "agenticcre.mcp.server_runner"

    # Get the src directory for PYTHONPATH
    src_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

    if env is None:
        env = os.environ
    server_env = {
        key: value for key, value in env.items() if _is_allowed_env_key(key)
    }
    # Always use this worktree's source, even if the caller set PYTHONPATH.
    server_env["PYTHONPATH"] = src_dir

    servers = {}
    for name in ["prediction", "optimization", "analysis", "discovery", "synthesis", "mammalian"]:
        servers[name] = {
            "command": python,
            "args": ["-m", module, name],
            "env": dict(server_env),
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
