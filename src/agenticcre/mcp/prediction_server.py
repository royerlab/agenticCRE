"""
MCP server for prediction and lookup tools.

Wraps Decima (zebrafish) and CODA (human) prediction/lookup functions
as MCP tools for the Claude Agent SDK.

Tools (5):
- decima_predict: Predict activity across 304 zebrafish cell types
- decima_filter_tasks: Get target/background task indices
- decima_list_celltypes: List available cell types at a timepoint
- coda_predict: Predict activity in K562/HepG2/SKNSH (human)
- coda_list_celltypes: List available human cell types
"""

import asyncio
import json
from typing import Any, Dict

from claude_agent_sdk import tool, create_sdk_mcp_server

from agenticcre.mcp.schema_utils import enrich_description

# Lazy imports to avoid loading heavy dependencies at module level
_decima = None
_coda = None


def _get_decima():
    global _decima
    if _decima is None:
        from agenticcre.sdk.tools import decima_tools as _decima
    return _decima


def _get_coda():
    global _coda
    if _coda is None:
        from agenticcre.sdk.tools import coda_tools as _coda
    return _coda


# ---------------------------------------------------------------------------
# Decima tools (zebrafish)
# ---------------------------------------------------------------------------

@tool(
    "decima_predict",
    enrich_description(
        "Predict regulatory activity of a DNA sequence across 304 zebrafish "
        "cell types at various developmental timepoints. Returns summary "
        "statistics (mean, max, min, std) of the predicted activity",
        "decima_predict",
        when_to_use="Use FIRST to assess baseline before optimization",
    ),
    {
        "type": "object",
        "properties": {
            "sequence": {
                "type": "string",
                "description": "DNA sequence to predict (e.g., 200bp enhancer). Must contain only A, T, C, G characters.",
            },
            "cargo_seq": {
                "type": "string",
                "description": "Cargo sequence appended after element. Defaults to EBFP (717bp) to match training constructs. Pass empty string for no cargo.",
            },
        },
        "required": ["sequence"],
    },
)
async def decima_predict_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_decima()
    result = await asyncio.to_thread(mod.decima_predict, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "decima_filter_tasks",
    enrich_description(
        "Filter Decima prediction tasks by cell type and timepoint. "
        "Returns indices of target cell type tasks and background (all other) tasks. "
        "Use this before optimization to identify which tasks to optimize for",
        "decima_filter_tasks",
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {
                "type": "string",
                "description": "Target cell type name (e.g., 'myotome', 'neural_crest', 'notochord')",
            },
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint (e.g., '16hpf', '24hpf')",
                "default": "16hpf",
            },
        },
        "required": ["target_celltype"],
    },
)
async def decima_filter_tasks_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_decima()
    result = await asyncio.to_thread(mod.decima_filter_tasks, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "decima_list_celltypes",
    enrich_description(
        "List all available cell types at a given developmental timepoint. "
        "Use this to discover what cell types can be targeted for optimization",
        "decima_list_celltypes",
    ),
    {
        "type": "object",
        "properties": {
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint (e.g., '16hpf')",
                "default": "16hpf",
            },
        },
        "required": [],
    },
)
async def decima_list_celltypes_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_decima()
    result = await asyncio.to_thread(mod.decima_list_celltypes, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# CODA tools (human)
# ---------------------------------------------------------------------------

@tool(
    "coda_predict",
    enrich_description(
        "Predict regulatory activity of a DNA sequence across K562, HepG2, "
        "and SKNSH human cell types using the CODA/Malinois MPRA-trained model. "
        "Returns activity scores (log2 fold change) and specificity metrics",
        "coda_predict",
        when_to_use="Use for human sequence evaluation or cross-species validation",
    ),
    {
        "type": "object",
        "properties": {
            "sequence": {
                "type": "string",
                "description": "DNA sequence to predict (200bp). Must contain only A, T, C, G characters.",
            },
            "reverse_complement": {
                "type": "boolean",
                "description": "Whether to also predict the reverse complement (default: True)",
                "default": True,
            },
        },
        "required": ["sequence"],
    },
)
async def coda_predict_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_coda()
    result = await asyncio.to_thread(mod.coda_predict, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "coda_list_celltypes",
    enrich_description(
        "List all available cell types for CODA predictions. "
        "Returns K562 (blood/myeloid), HepG2 (liver), and SKNSH (neural) "
        "human cell lines with descriptions",
        "coda_list_celltypes",
    ),
    {
        "type": "object",
        "properties": {},
        "required": [],
    },
)
async def coda_list_celltypes_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_coda()
    result = await asyncio.to_thread(mod.coda_list_celltypes)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Server factory
# ---------------------------------------------------------------------------

def create_prediction_server():
    """Create the prediction MCP server with all 5 prediction/lookup tools."""
    return create_sdk_mcp_server(
        "prediction",
        version="1.0.0",
        tools=[
            decima_predict_mcp,
            decima_filter_tasks_mcp,
            decima_list_celltypes_mcp,
            coda_predict_mcp,
            coda_list_celltypes_mcp,
        ],
    )
