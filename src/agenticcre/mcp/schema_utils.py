"""
Schema conversion utilities for MCP tool wrappers.

Converts existing Anthropic API tool schemas to SDK @tool format
and enriches tool descriptions with risk/guidance metadata.

Usage:
    from agenticcre.mcp.schema_utils import enrich_description

    desc = enrich_description(
        base="Predict regulatory activity...",
        tool_name="decima_predict",
        risk_tier="MEDIUM",
        when_to_use="Use FIRST to assess baseline before optimization.",
    )
"""

from typing import Optional

from agenticcre.sdk.prompts import TOOL_RISK_CLASSIFICATION


def get_risk_tier(tool_name: str) -> str:
    """
    Get the risk tier for a tool from the classification map.

    Args:
        tool_name: Tool name (without MCP prefix)

    Returns:
        Risk tier string: "HIGH", "MEDIUM", or "LOW"
    """
    return TOOL_RISK_CLASSIFICATION.get(tool_name, "MEDIUM")


def enrich_description(
    base: str,
    tool_name: str,
    risk_tier: Optional[str] = None,
    when_to_use: str = "",
    prerequisites: str = "",
) -> str:
    """
    Enrich a tool description with risk classification and usage guidance.

    Appends risk tier and guidance notes to the base description so the
    orchestrating agent can make informed tool selection decisions.

    Args:
        base: Original tool description
        tool_name: Tool name for risk lookup
        risk_tier: Override risk tier (defaults to lookup from TOOL_RISK_CLASSIFICATION)
        when_to_use: Brief guidance on when to use this tool
        prerequisites: Any prerequisites before calling

    Returns:
        Enriched description string
    """
    tier = risk_tier or get_risk_tier(tool_name)

    parts = [base.rstrip(".")]

    if when_to_use:
        parts.append(when_to_use.rstrip("."))

    if prerequisites:
        parts.append(f"Prerequisites: {prerequisites.rstrip('.')}")

    parts.append(f"Risk: {tier}")

    return ". ".join(parts) + "."
