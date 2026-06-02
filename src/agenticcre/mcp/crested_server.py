"""MCP server for the CREsted (DeepZebraFish) accessibility oracle.

OPTIONAL / PHASE 2 / ISOLATED. Registered only when AGENTICCRE_ENABLE_CRESTED=1
(see mcp/__init__.py). Handlers lazy-import the SDK tools (and therefore Keras),
so importing this module is safe in the default gReLu env.
"""
from __future__ import annotations

import asyncio
import json
from typing import Any, Dict

from claude_agent_sdk import create_sdk_mcp_server, tool

from agenticcre.mcp.schema_utils import enrich_description

_crested = None


def _get_crested():
    global _crested
    if _crested is None:
        from agenticcre.sdk.tools import crested_tools as _crested
    return _crested


def _json_content(result: Any) -> Dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "crested_predict",
    enrich_description(
        "Predict cell-type-specific chromatin ACCESSIBILITY (not gene "
        "expression) for a DNA sequence using the CREsted DeepZebraFish model",
        "crested_predict",
        risk_tier="MEDIUM",
        when_to_use="Use for zebrafish accessibility scoring as an alternative oracle to Decima",
    ),
    {
        "type": "object",
        "properties": {
            "sequence": {"type": ["string", "array"], "items": {"type": "string"}},
            "celltypes": {"type": "array", "items": {"type": ["string", "integer"]}},
            "model_name": {"type": "string", "default": "DeepZebraFish"},
            "batch_size": {"type": "integer", "default": 128},
        },
        "required": ["sequence"],
    },
)
async def crested_predict_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_crested()
    result = await asyncio.to_thread(mod.crested_predict, **args)
    return _json_content(result)


@tool(
    "crested_design",
    enrich_description(
        "Design synthetic enhancers for a target zebrafish cell-type class via "
        "CREsted in-silico evolution",
        "crested_design",
        risk_tier="HIGH",
        when_to_use="Use to generate accessibility-optimized candidate sequences",
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {"type": ["string", "integer"]},
            "n_sequences": {"type": "integer", "default": 1},
            "n_mutations": {"type": "integer", "default": 10},
            "model_name": {"type": "string", "default": "DeepZebraFish"},
            "objective": {
                "type": "string",
                "enum": ["target", "simple_gap", "log_gap"],
                "default": "target",
            },
            "off_target_celltypes": {
                "type": "array",
                "items": {"type": ["string", "integer"]},
            },
        },
        "required": ["target_celltype"],
    },
)
async def crested_design_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_crested()
    result = await asyncio.to_thread(mod.crested_design, **args)
    return _json_content(result)


@tool(
    "crested_list_celltypes",
    enrich_description(
        "List the DeepZebraFish output classes (639 cell-type x timepoint), "
        "optionally filtered by a substring",
        "crested_list_celltypes",
        risk_tier="LOW",
        when_to_use="Use before crested_predict/crested_design to resolve class labels",
    ),
    {
        "type": "object",
        "properties": {
            "contains": {"type": "string"},
            "model_name": {"type": "string", "default": "DeepZebraFish"},
            "max_rows": {"type": "integer", "default": 200},
        },
        "required": [],
    },
)
async def crested_list_celltypes_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_crested()
    result = await asyncio.to_thread(mod.crested_list_celltypes, **args)
    return _json_content(result)


def create_crested_server():
    """Create the CREsted MCP server with 3 tools."""
    return create_sdk_mcp_server(
        "crested",
        version="0.1.0",
        tools=[
            crested_predict_mcp,
            crested_design_mcp,
            crested_list_celltypes_mcp,
        ],
    )


__all__ = [
    "create_crested_server",
    "crested_predict_mcp",
    "crested_design_mcp",
    "crested_list_celltypes_mcp",
]
