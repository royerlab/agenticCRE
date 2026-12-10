"""
MCP (Model Context Protocol) server wrappers for AgenticCRE tools.

This package wraps all existing tool functions as MCP tools organized
into 6 domain-specific servers:

- prediction: Decima/gReLU prediction and lookup (9 tools)
- optimization: Sequence optimization with SLURM routing (13 tools)
- analysis: Motif scanning, validation, naturalness scoring + QC (17 tools)
- discovery: Atlas data, ATAC-seq, DE analysis, promoter extraction (20 tools)
- synthesis: report_subagent, verification_subagent, record_step (3 own tools),
  plus the 2 session-report tools it serves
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

from agenticcre.mcp.prediction_server import create_prediction_server
from agenticcre.mcp.optimization_server import create_optimization_server
from agenticcre.mcp.analysis_server import create_analysis_server
from agenticcre.mcp.discovery_server import create_discovery_server
from agenticcre.mcp.synthesis_server import create_synthesis_server
from agenticcre.mcp.mammalian_server import create_mammalian_server


def create_all_servers() -> dict:
    """
    Create all 6 MCP servers as a dict suitable for ClaudeAgentOptions.mcp_servers.

    Returns:
        Dict mapping server names to McpSdkServerConfig objects
    """
    return {
        "prediction": create_prediction_server(),
        "optimization": create_optimization_server(),
        "analysis": create_analysis_server(),
        "discovery": create_discovery_server(),
        "synthesis": create_synthesis_server(),
        "mammalian": create_mammalian_server(),
    }


__all__ = [
    "create_prediction_server",
    "create_optimization_server",
    "create_analysis_server",
    "create_discovery_server",
    "create_synthesis_server",
    "create_mammalian_server",
    "create_all_servers",
]
