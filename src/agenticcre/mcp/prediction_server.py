"""
MCP server for prediction and lookup tools.

Wraps Decima (zebrafish) and gReLU (human + mouse) prediction/lookup functions
as MCP tools for the Claude Agent SDK.

Active dispatcher tools (D-1 in role-based-agent-refactor-DECISIONS.md):
- predict_activity:  model-agnostic prediction (decima | daniodecima | grelu-*)
- filter_celltypes:  model-agnostic celltype filtering
- list_celltypes:    model-agnostic celltype listing

Native tools retained for fine-grained control:
- decima_predict / decima_filter_tasks / decima_list_celltypes
  (also surface as deprecation aliases — see commit
  ``deprecation aliases for decima_*``).
- grelu_predict / grelu_list_celltypes (kept under their model-aware
  names; D-1 exempts gReLU because it is a *family* of models).

CODA/Malinois tools are deprecated as of 2026-04-23 — superseded by
``grelu_predict`` / ``grelu_optimize`` with model='mpra-gosai'.
"""

import asyncio
import json
import warnings
from typing import Any, Dict, List, Tuple

from claude_agent_sdk import tool
from agenticcre.mcp.server_factory import create_sdk_mcp_server

from agenticcre.mcp.dispatch_args import (
    PREDICTION_KEYS,
    drop_other_backend_args,
    report_ignored_args,
)
from agenticcre.mcp.schema_utils import enrich_description
from agenticcre.mcp.slurm_wrapper import execute_with_slurm
# Stage defaults and stage validation live in ONE place,
# `sdk.tools.decima_tools`, because a stage default that is not the configured
# checkpoint's comes back as a green zero-target/zero-background result rather
# than as an error. Importing it here is safe: the stage helpers pull in nothing
# heavier than `agenticcre.data.paths`, and the schemas need them at import
# time. `_get_decima()` below stays lazy for the tool bodies.
from agenticcre.sdk.tools.decima_tools import (
    checkpoint_head_phrase,
    stage_schema_fields,
)
# Schema text and the dispatcher name rule for gReLU models, built-in and
# custom. This module imports nothing heavier than the standard library.
from agenticcre.tools.custom_models import (
    DISPATCHER_MODEL_DESCRIPTION,
    MODEL_ARG_DESCRIPTION,
    ORGANISM_ARG_DESCRIPTION,
    grelu_name_from_dispatcher,
)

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


@tool(
    "decima_predict",
    enrich_description(
        "Predict regulatory activity of a DNA sequence across "
        + checkpoint_head_phrase()
        + ". Returns summary statistics (mean, max, min, std) of the "
        "predicted activity. When a target_celltype is supplied the result "
        "also carries log_gap plus a log_gap_definition_id / log_gap_formula "
        "/ log_gap_epsilon block naming which specificity formula the value "
        "holds. Read that block before comparing a log_gap against any other "
        "number: the name alone has meant four different formulas in this "
        "repository",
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
            "legacy_scaffold": {
                "type": "boolean", "default": False,
                "description": "Decima only: explicitly use element-at-anchor placement without minimal promoter. Does not change insertion site.",
            },
            "return_full": {
                "type": "boolean", "default": False,
                "description": "Decima only: return the complete per-task activity vector under predictions for off-target analysis; indices follow checkpoint tasks.",
            },
            "cargo_seq": {
                "type": "string",
                "description": 'Leave unset for the realistic minP + mNeonGreen + polyA scaffold. Non-default cargo (including empty string) or fp_name removes minP; scores differ from default runs. Use legacy_scaffold=true to acknowledge this. The EBFP default value remains a compatibility sentinel.',
            },
            "target_celltype": {
                "type": ["string", "array"],
                "items": {"type": "string"},
                "description": (
                    "Optional target cell type, or a LIST of them. When "
                    "given, the prediction is split into target vs background "
                    "heads and target_mean / background_mean / log_gap are "
                    "added to the result."
                ),
            },
            # The wrapper has always taken a stage; this schema declared none,
            # so the agent could not set one and silently got the default.
            "timepoint": stage_schema_fields(
                "Developmental stage for the target-vs-background split. ONE "
                "stage string, or a LIST of stage strings to pool the heads "
                "at every listed stage into the target set. Only read when "
                "target_celltype is given."
            ),
        },
        "required": ["sequence"],
    },
)
async def decima_predict_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    """Deprecated alias (D-1): forwards to predict_activity(model='decima').

    Native tool name kept registered for backward-compat. Emits a
    ``DeprecationWarning`` so callers know to migrate to the dispatcher.
    """
    warnings.warn(
        "decima_predict is deprecated; use predict_activity(model='decima') "
        "instead (D-1 in role-based-agent-refactor-DECISIONS.md).",
        DeprecationWarning,
        stacklevel=2,
    )
    mod = _get_decima()
    result = await execute_with_slurm(
        "decima_predict", args, direct_handler=lambda name, payload: mod.decima_predict(**payload),
    )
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
            "timepoint": stage_schema_fields(
                "Developmental stage. ONE stage string, or a LIST of stage "
                "strings to report the heads at every listed stage."
            ),
        },
        "required": ["target_celltype"],
    },
)
async def decima_filter_tasks_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    """Deprecated alias (D-1): forwards to filter_celltypes(model='decima')."""
    warnings.warn(
        "decima_filter_tasks is deprecated; use "
        "filter_celltypes(model='decima') instead (D-1).",
        DeprecationWarning,
        stacklevel=2,
    )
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
            "timepoint": stage_schema_fields(
                "Developmental stage. ONE stage string, or a LIST of stage "
                "strings to get the union of the vocabularies at those "
                "stages."
            ),
        },
        "required": [],
    },
)
async def decima_list_celltypes_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    """Deprecated alias (D-1): forwards to list_celltypes(model='decima')."""
    warnings.warn(
        "decima_list_celltypes is deprecated; use "
        "list_celltypes(model='decima') instead (D-1).",
        DeprecationWarning,
        stacklevel=2,
    )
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
            "device": {
                "type": ["string", "integer"],
                "description": (
                    'cpu, cuda, cuda:N, or GPU index; omitted selects CUDA 0 when available, otherwise CPU.'
                ),
            },
            "sequence": {
                "type": "string",
                "description": (
                    "DNA sequence. For mpra-gosai/catlas, the element itself (~200bp). "
                    "For borzoi, the full 524kb context around the element."
                ),
            },
            "organism": {
                "type": "string",
                "default": "human",
                "description": ORGANISM_ARG_DESCRIPTION,
            },
            "model": {
                "type": "string",
                "default": "mpra-gosai",
                "description": MODEL_ARG_DESCRIPTION,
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
    result = await execute_with_slurm(
        "grelu_predict", args, direct_handler=lambda name, payload: mod.grelu_predict(**payload),
    )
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
            "device": {
                "type": ["string", "integer"],
                "description": (
                    'cpu, cuda, cuda:N, or GPU index; omitted selects CUDA 0 when available, otherwise CPU.'
                ),
            },
            "organism": {
                "type": "string",
                "default": "human",
                "description": ORGANISM_ARG_DESCRIPTION,
            },
            "model": {
                "type": "string",
                "default": "mpra-gosai",
                "description": MODEL_ARG_DESCRIPTION,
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


@tool(
    "list_models",
    enrich_description(
        "List every gReLU (model, organism) pair these tools accept: the four "
        "built-in checkpoints plus anything registered in "
        "configs/custom_models.yaml or named by AGENTICCRE_CUSTOM_MODELS. Each "
        "row carries the model name, the organism, the input length, whether "
        "the model needs a whole-locus input, and where its weights come from. "
        "Loads no weights and reads no network. Zebrafish Decima is a separate "
        "backend, reached with model='decima' or 'daniodecima'",
        "list_models",
        when_to_use=(
            "Use when you need a model other than borzoi, catlas or "
            "mpra-gosai, or to check which organism a model covers"
        ),
    ),
    {"type": "object", "properties": {}, "required": []},
)
async def list_models_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_grelu()
    result = await asyncio.to_thread(mod.grelu_list_models)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Role-agnostic dispatchers (D-1: predict_activity, filter_celltypes,
# list_celltypes)
# ---------------------------------------------------------------------------
#
# These are thin dispatchers over Decima (zebrafish) and gReLU (human/mouse).
# The ``model`` arg picks the underlying function. They reuse the existing
# implementation modules — no duplicated logic.


# A dispatcher name routes to gReLU when it carries the ``grelu-`` prefix;
# `grelu_name_from_dispatcher` strips it. The built-in names 'grelu-borzoi',
# 'grelu-catlas' and 'grelu-mpra-gosai' follow that rule, and so does a
# checkpoint registered in configs/custom_models.yaml. There is deliberately no
# second table of model names here: GReLUTools rejects a name that neither
# registry holds, so the registries stay the one place that decides.

_UNKNOWN_MODEL_HINT = (
    "Choices: 'decima', 'daniodecima', or 'grelu-<name>' for a gReLU model. "
    "Call list_models for every registered gReLU name."
)


def _resolve_predict(args: Dict[str, Any]) -> Tuple[str, Dict[str, Any], List[str]]:
    """Pick the function for predict_activity and build its keyword arguments.

    Both routes call this. _dispatch_predict runs the function in this process.
    predict_activity_mcp sends the payload to a scheduler job, and the job calls
    the function by name without passing through _dispatch_predict.

    Returns (tool_name, payload, dropped). The keys in ``dropped`` belong to the
    other backend. They are already removed from ``payload``.
    """
    model = args.get("model", "decima")
    payload = {k: v for k, v in args.items() if k != "model"}

    if model in ("decima", "daniodecima"):
        # daniodecima is the zebrafish checkpoint name; decima_predict
        # already loads the appropriate weights based on environment.
        tool_name = "decima_predict"
    elif grelu_name_from_dispatcher(model):
        # Schema clients can materialize false defaults for Decima-only controls.
        # A false value is removed without a report. A true value raises.
        for key in ("legacy_scaffold", "return_full"):
            if payload.pop(key, False):
                raise ValueError(f"{key}=True is supported only for Decima predictions")
        tool_name = "grelu_predict"
    else:
        raise ValueError(f"Unknown model={model!r}. {_UNKNOWN_MODEL_HINT}")

    dropped = drop_other_backend_args(model, payload, PREDICTION_KEYS)
    if tool_name == "grelu_predict":
        payload["model"] = grelu_name_from_dispatcher(model)
    return tool_name, payload, dropped


def _dispatch_predict(args: Dict[str, Any]) -> Dict[str, Any]:
    """Core dispatch for predict_activity (sync, called via to_thread)."""
    tool_name, payload, dropped = _resolve_predict(args)
    if tool_name == "decima_predict":
        result = _get_decima().decima_predict(**payload)
    else:
        result = _get_grelu().grelu_predict(**payload)
    return report_ignored_args(result, dropped, args.get("model", "decima"))


def _dispatch_filter_celltypes(args: Dict[str, Any]) -> Dict[str, Any]:
    """Core dispatch for filter_celltypes."""
    model = args.get("model", "decima")
    payload = {k: v for k, v in args.items() if k != "model"}
    dropped = drop_other_backend_args(model, payload, PREDICTION_KEYS)

    if model in ("decima", "daniodecima"):
        result = _get_decima().decima_filter_tasks(**payload)
    elif grelu_name_from_dispatcher(model):
        # gReLU surfaces filtering through list_celltypes(contains=...)
        # which returns the filtered tracks subset. Map there.
        payload["model"] = grelu_name_from_dispatcher(model)
        result = _get_grelu().grelu_list_celltypes(**payload)
    else:
        raise ValueError(f"Unknown model={model!r}. {_UNKNOWN_MODEL_HINT}")
    return report_ignored_args(result, dropped, model)


def _dispatch_list_celltypes(args: Dict[str, Any]) -> Dict[str, Any]:
    """Core dispatch for list_celltypes."""
    model = args.get("model", "decima")
    payload = {k: v for k, v in args.items() if k != "model"}
    dropped = drop_other_backend_args(model, payload, PREDICTION_KEYS)

    if model in ("decima", "daniodecima"):
        result = _get_decima().decima_list_celltypes(**payload)
    elif grelu_name_from_dispatcher(model):
        payload["model"] = grelu_name_from_dispatcher(model)
        result = _get_grelu().grelu_list_celltypes(**payload)
    else:
        raise ValueError(f"Unknown model={model!r}. {_UNKNOWN_MODEL_HINT}")
    return report_ignored_args(result, dropped, model)


@tool(
    "predict_activity",
    enrich_description(
        "Predict regulatory activity for a DNA sequence using the "
        "selected oracle model. Dispatches to Decima for zebrafish "
        "(``model='decima'`` or ``'daniodecima'``) or to gReLU for "
        "human/mouse (``model='grelu-borzoi' | 'grelu-catlas' | "
        "'grelu-mpra-gosai'``). Returns summary statistics plus model-"
        "specific output keys. A Decima result that carries log_gap also "
        "carries log_gap_definition_id / log_gap_formula / log_gap_epsilon "
        "naming the formula behind the value; branch on that id rather than "
        "on the key name",
        "predict_activity",
        when_to_use="Use as the default predictor; pick the right model via the model= kwarg",
    ),
    {
        "type": "object",
        "properties": {
            "device": {
                "type": ["string", "integer"],
                "description": (
                    'gReLU only: cpu, cuda, cuda:N, or GPU index; omitted selects CUDA 0 when available, otherwise CPU.'
                ),
            },
            "sequence": {
                "type": "string",
                "description": "DNA sequence (ATCG only).",
            },
            "model": {
                "type": "string",
                "default": "decima",
                "description": (
                    "Which oracle to call. ``decima``/``daniodecima`` -> "
                    "Decima (zebrafish), scoring across "
                    + checkpoint_head_phrase()
                    + ". "
                    + DISPATCHER_MODEL_DESCRIPTION
                ),
            },
            "legacy_scaffold": {
                "type": "boolean", "default": False,
                "description": "Decima only: explicitly use element-at-anchor placement without minimal promoter. Does not change insertion site.",
            },
            "return_full": {
                "type": "boolean", "default": False,
                "description": "Decima only: return the complete per-task activity vector under predictions for off-target analysis; indices follow checkpoint tasks.",
            },
            "cargo_seq": {
                "type": "string",
                "description": 'Leave unset for the realistic minP + mNeonGreen + polyA scaffold. Non-default cargo (including empty string) or fp_name removes minP; scores differ from default runs. Use legacy_scaffold=true to acknowledge this. The EBFP default value remains a compatibility sentinel.',
            },
            # This dispatcher declared NEITHER target_celltype nor timepoint,
            # although it forwards **args to decima_predict, which takes both.
            # So the target-vs-background split (T / B / log_gap) was
            # unreachable from the dispatcher and the stage silently fell back
            # to the default.
            "target_celltype": {
                "type": ["string", "array"],
                "items": {"type": "string"},
                "description": (
                    "Decima only: optional target cell type, or a LIST of "
                    "them. When given, target_mean / background_mean / "
                    "log_gap are added to the result."
                ),
            },
            "timepoint": stage_schema_fields(
                "Decima only: developmental stage for the target-vs-"
                "background split. ONE stage string, or a LIST of stage "
                "strings. Only read when target_celltype is given."
            ),
            "organism": {
                "type": "string",
                "default": "human",
                "description": "gReLU only. " + ORGANISM_ARG_DESCRIPTION,
            },
            "celltypes": {
                "type": "array",
                "items": {"type": ["string", "integer"]},
                "description": (
                    "gReLU only: celltype name queries (substring) or "
                    "integer track indices."
                ),
            },
            "aggregate_length": {
                "type": "string",
                "enum": ["sum", "mean", "max"],
                "default": "sum",
                "description": "gReLU only: how to aggregate over the prediction window.",
            },
        },
        "required": ["sequence"],
    },
)
async def predict_activity_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    tool_name, payload, dropped = _resolve_predict(args)
    result = await execute_with_slurm(
        tool_name, payload, direct_handler=lambda name, data: _dispatch_predict(args),
    )
    # A scheduler job never saw the filter, so report the dropped keys here. The
    # in-process route has reported the same keys already.
    result = report_ignored_args(result, dropped, args.get("model", "decima"))
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "filter_celltypes",
    enrich_description(
        "Filter / discover celltypes for the selected oracle. For Decima, "
        "returns target/background task index splits (proxy for Decima's "
        "decima_filter_tasks). For gReLU, returns matching tracks from "
        "the model's tasks metadata",
        "filter_celltypes",
        when_to_use="Use BEFORE optimization to verify celltype names exist in the chosen model",
    ),
    {
        "type": "object",
        "properties": {
            "device": {
                "type": ["string", "integer"],
                "description": (
                    'gReLU only: cpu, cuda, cuda:N, or GPU index; omitted selects CUDA 0 when available, otherwise CPU.'
                ),
            },
            "model": {
                "type": "string",
                "default": "decima",
                "description": (
                    "Which oracle to call. ``decima``/``daniodecima`` -> "
                    "Decima (zebrafish). "
                    + DISPATCHER_MODEL_DESCRIPTION
                ),
            },
            "target_celltype": {
                "type": "string",
                "description": "Decima only: target celltype name.",
            },
            "timepoint": stage_schema_fields(
                "Decima only: developmental stage. ONE stage string, or a "
                "LIST of stage strings."
            ),
            "organism": {
                "type": "string",
                "default": "human",
                "description": "gReLU only. " + ORGANISM_ARG_DESCRIPTION,
            },
            "contains": {
                "type": "string",
                "description": "gReLU only: substring filter across track metadata columns.",
            },
            "assay": {
                "type": "string",
                "description": "gReLU only: 'RNA' / 'ATAC' / 'CAGE' filter (Borzoi).",
            },
            "max_rows": {
                "type": "integer",
                "default": 200,
                "description": "gReLU only: cap returned rows.",
            },
        },
        "required": [],
    },
)
async def filter_celltypes_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    result = await asyncio.to_thread(_dispatch_filter_celltypes, args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "list_celltypes",
    enrich_description(
        "List available celltypes for the selected oracle. Dispatches to "
        "Decima or gReLU based on the ``model`` kwarg. Use to discover "
        "valid celltype names before optimization or filtering",
        "list_celltypes",
        when_to_use="Use FIRST to confirm a celltype exists in the chosen model",
    ),
    {
        "type": "object",
        "properties": {
            "device": {
                "type": ["string", "integer"],
                "description": (
                    'gReLU only: cpu, cuda, cuda:N, or GPU index; omitted selects CUDA 0 when available, otherwise CPU.'
                ),
            },
            "model": {
                "type": "string",
                "default": "decima",
                "description": (
                    "Which oracle to call. ``decima``/``daniodecima`` -> "
                    "Decima (zebrafish). "
                    + DISPATCHER_MODEL_DESCRIPTION
                ),
            },
            "timepoint": stage_schema_fields(
                "Decima only: developmental stage. ONE stage string, or a "
                "LIST of stage strings."
            ),
            "organism": {
                "type": "string",
                "default": "human",
                "description": "gReLU only. " + ORGANISM_ARG_DESCRIPTION,
            },
            "contains": {
                "type": "string",
                "description": "gReLU only: substring filter across track metadata columns.",
            },
            "assay": {
                "type": "string",
                "description": "gReLU only: 'RNA' / 'ATAC' / 'CAGE' filter (Borzoi).",
            },
            "max_rows": {
                "type": "integer",
                "default": 200,
                "description": "gReLU only: cap returned rows.",
            },
        },
        "required": [],
    },
)
async def list_celltypes_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    result = await asyncio.to_thread(_dispatch_list_celltypes, args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Server factory
# ---------------------------------------------------------------------------

def create_prediction_server():
    """Create the prediction MCP server.

    Tools (9): 3 Decima (zebrafish) + 2 gReLU (human + mouse) + list_models +
    3 role-agnostic dispatchers (predict_activity / filter_celltypes /
    list_celltypes) per D-1. CODA/Malinois is deprecated — use
    grelu_predict(model='mpra-gosai') instead.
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
            list_models_mcp,
            predict_activity_mcp,
            filter_celltypes_mcp,
            list_celltypes_mcp,
        ],
    )
