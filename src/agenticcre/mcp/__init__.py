"""
MCP (Model Context Protocol) server wrappers for AgenticCRE tools.

This package wraps all existing tool functions as MCP tools organized
into 6 domain-specific servers:

- prediction: Decima/gReLU prediction and lookup (8 tools)
- optimization: Sequence optimization with SLURM routing (13 tools)
- analysis: Motif scanning, validation, naturalness scoring + QC (13 tools)
- discovery: Atlas data, ATAC-seq, DE analysis, promoter extraction (12 tools)
- synthesis: report_subagent + verification_subagent (M3, 2026-05-04)
- mammalian: Human/mouse CRE design wrappers (4 tools)

Usage:
    from agenticcre.mcp import (
        create_prediction_server,
        create_optimization_server,
        create_analysis_server,
        create_discovery_server,
        create_synthesis_server,
        create_mammalian_server,
    )

    # Create all 6 MCP servers for ClaudeAgentOptions
    servers = create_all_servers()
"""

import os

from agenticcre.mcp.prediction_server import create_prediction_server
from agenticcre.mcp.optimization_server import create_optimization_server
from agenticcre.mcp.analysis_server import create_analysis_server
from agenticcre.mcp.discovery_server import create_discovery_server
from agenticcre.mcp.synthesis_server import create_synthesis_server
from agenticcre.mcp.mammalian_server import create_mammalian_server


def _crested_enabled() -> bool:
    """CREsted is OPTIONAL/gated — only registered when explicitly enabled."""
    return os.environ.get("AGENTICCRE_ENABLE_CRESTED") == "1"


def create_all_servers() -> dict:
    """
    Create the always-on MCP servers, plus the gated CREsted server when
    AGENTICCRE_ENABLE_CRESTED=1. Returns a dict for ClaudeAgentOptions.mcp_servers.
    """
    servers = {
        "prediction": create_prediction_server(),
        "optimization": create_optimization_server(),
        "analysis": create_analysis_server(),
        "discovery": create_discovery_server(),
        "synthesis": create_synthesis_server(),
        "mammalian": create_mammalian_server(),
    }
    if _crested_enabled():
        # Import inside the guard so Keras/CREsted are never touched by default.
        from agenticcre.mcp.crested_server import create_crested_server

        servers["crested"] = create_crested_server()
    return servers


__all__ = [
    "create_prediction_server",
    "create_optimization_server",
    "create_analysis_server",
    "create_discovery_server",
    "create_synthesis_server",
    "create_mammalian_server",
    "create_all_servers",
]
