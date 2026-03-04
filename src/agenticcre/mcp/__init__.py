"""
MCP (Model Context Protocol) server wrappers for AgenticCRE tools.

This package wraps all existing tool functions as MCP tools organized
into 4 domain-specific servers:

- prediction: Decima/CODA prediction and lookup (5 tools)
- optimization: Sequence optimization with SLURM routing (10 tools)
- analysis: Motif scanning, validation, naturalness scoring (12 tools)
- discovery: Atlas data, ATAC-seq, DE analysis, promoter extraction (12 tools)

Usage:
    from agenticcre.mcp import (
        create_prediction_server,
        create_optimization_server,
        create_analysis_server,
        create_discovery_server,
    )

    # Create all 4 MCP servers for ClaudeAgentOptions
    servers = create_all_servers()
"""

from agenticcre.mcp.prediction_server import create_prediction_server
from agenticcre.mcp.optimization_server import create_optimization_server
from agenticcre.mcp.analysis_server import create_analysis_server
from agenticcre.mcp.discovery_server import create_discovery_server


def create_all_servers() -> dict:
    """
    Create all 4 MCP servers as a dict suitable for ClaudeAgentOptions.mcp_servers.

    Returns:
        Dict mapping server names to McpSdkServerConfig objects
    """
    return {
        "prediction": create_prediction_server(),
        "optimization": create_optimization_server(),
        "analysis": create_analysis_server(),
        "discovery": create_discovery_server(),
    }


__all__ = [
    "create_prediction_server",
    "create_optimization_server",
    "create_analysis_server",
    "create_discovery_server",
    "create_all_servers",
]
