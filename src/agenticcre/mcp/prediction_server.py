"""
MCP server for prediction and lookup tools.

Wraps Decima (zebrafish) and gReLU (human + mouse) prediction/lookup functions
as MCP tools for the Claude Agent SDK.

Tools (6):
- decima_predict: Predict activity across 304 zebrafish cell types
- decima_filter_tasks: Get target/background task indices
- decima_list_celltypes: List available zebrafish cell types at a timepoint
- grelu_predict: Predict activity via gReLU (Borzoi/ATAC-CATlas/MPRA-Gosai)
- grelu_list_celltypes: List / filter available tracks in a gReLU model

CODA/Malinois tools are deprecated as of 2026-04-23 — superseded by
`grelu_predict` / `grelu_optimize` with model='mpra-gosai'.
"""

import asyncio
import json
from typing import Any, Dict

from claude_agent_sdk import tool, create_sdk_mcp_server

from agenticcre.mcp.schema_utils import enrich_description

# Lazy imports to avoid loading heavy dependencies at module level
_decima = None
_grelu = None


def _get_decima():
    global _decima
    if _decima is None:
        from agenticcre.sdk.tools import decima_tools as _decima
    return _decima


def _get_grelu():
    global _grelu
    if _grelu is None:
        from agenticcre.sdk.tools import grelu_tools as _grelu
    return _grelu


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
# gReLU tools (human + mouse via Borzoi, ATAC-CATlas, MPRA-Gosai)
# ---------------------------------------------------------------------------

@tool(
    "grelu_predict",
    enrich_description(
        "Predict regulatory activity for a DNA sequence using a gReLU model. "
        "Supports Borzoi (human/mouse, 524kb, 7,611/2,608 tracks), "
        "ATAC-CATlas (human, 204 cell types, binary accessibility), and "
        "MPRA-Gosai (human, K562/HepG2/SKNSH log2FC). For Borzoi, the input "
        "sequence must already be 524kb — use the construct registry to wrap "
        "a 200bp element in AAVS1/Rosa26 flanks first",
        "grelu_predict",
        when_to_use="Use for human OR mouse sequence evaluation",
    ),
    {
        "type": "object",
        "properties": {
            "sequence": {
                "type": "string",
                "description": (
                    "DNA sequence. For mpra-gosai/catlas, the element itself (~200bp). "
                    "For borzoi, the full 524kb context around the element."
                ),
            },
            "organism": {
                "type": "string",
                "enum": ["human", "mouse"],
                "default": "human",
            },
            "model": {
                "type": "string",
                "enum": ["borzoi", "catlas", "mpra-gosai"],
                "default": "mpra-gosai",
                "description": (
                    "catlas and mpra-gosai are human-only; borzoi supports both species."
                ),
            },
            "celltypes": {
                "type": "array",
                "items": {"type": ["string", "integer"]},
                "description": (
                    "Celltype name queries (substring matched) or integer track indices. "
                    "Omit for summary stats only."
                ),
            },
            "aggregate_length": {
                "type": "string",
                "enum": ["sum", "mean", "max"],
                "default": "sum",
            },
        },
        "required": ["sequence"],
    },
)
async def grelu_predict_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_grelu()
    result = await asyncio.to_thread(mod.grelu_predict, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "grelu_list_celltypes",
    enrich_description(
        "List / filter available tracks (celltypes, assays) in a gReLU model. "
        "Use this BEFORE grelu_optimize to discover exact celltype names — the "
        "model's tasks metadata is authoritative. Supports substring search",
        "grelu_list_celltypes",
        when_to_use="Use first to discover valid target_celltype values",
    ),
    {
        "type": "object",
        "properties": {
            "organism": {
                "type": "string",
                "enum": ["human", "mouse"],
                "default": "human",
            },
            "model": {
                "type": "string",
                "enum": ["borzoi", "catlas", "mpra-gosai"],
                "default": "mpra-gosai",
            },
            "contains": {
                "type": "string",
                "description": (
                    "Case-insensitive substring matched across all string columns "
                    "(e.g., 'hepato', 'T cell', 'muscle')."
                ),
            },
            "assay": {
                "type": "string",
                "description": (
                    "Optional filter on the 'assay' column (e.g., 'RNA', 'ATAC', "
                    "'CAGE'). Only meaningful for Borzoi."
                ),
            },
            "max_rows": {
                "type": "integer",
                "default": 200,
            },
        },
        "required": [],
    },
)
async def grelu_list_celltypes_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_grelu()
    result = await asyncio.to_thread(mod.grelu_list_celltypes, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Server factory
# ---------------------------------------------------------------------------

def create_prediction_server():
    """Create the prediction MCP server.

    Tools: 3 Decima (zebrafish) + 2 gReLU (human + mouse) = 5 total.
    CODA/Malinois is deprecated — use grelu_predict(model='mpra-gosai') instead.
    """
    return create_sdk_mcp_server(
        "prediction",
        version="1.0.0",
        tools=[
            decima_predict_mcp,
            decima_filter_tasks_mcp,
            decima_list_celltypes_mcp,
            grelu_predict_mcp,
            grelu_list_celltypes_mcp,
        ],
    )
