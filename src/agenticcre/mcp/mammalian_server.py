"""MCP server for mammalian human/mouse CRE design tools.

Wraps Phase 4 mammalian SDK functions as MCP tools while keeping the tool surface
isolated from zebrafish orchestration. This server is intentionally additive: it
exposes high-level human/mouse helpers without changing the existing prediction,
optimization, discovery, analysis, or synthesis servers.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any, Dict, Optional, Tuple

from claude_agent_sdk import tool
from agenticcre.mcp.server_factory import create_sdk_mcp_server

from agenticcre.mcp.schema_utils import enrich_description
from agenticcre.mcp.slurm_wrapper import execute_with_slurm

_mammalian = None


def _get_mammalian():
    """Lazy import to avoid importing pandas/HF adapters at MCP package import."""
    global _mammalian
    if _mammalian is None:
        from agenticcre.sdk.tools import mammalian_tools as _mammalian
    return _mammalian


def _json_content(result: Any) -> Dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Prediction
# ---------------------------------------------------------------------------

@tool(
    "mammalian_predict",
    enrich_description(
        "Predict human or mouse regulatory activity using mammalian sequence "
        "models. Supports gReLU Borzoi, human ATAC-CATlas, human MPRA-Gosai, "
        "and human Decima prediction via the isolated gReLu-decima-hf env",
        "mammalian_predict",
        when_to_use="Use for high-level human/mouse sequence evaluation",
    ),
    {
        "type": "object",
        "properties": {
            "sequence": {"type": "string", "description": "DNA sequence to evaluate."},
            "organism": {
                "type": "string",
                "enum": ["human", "mouse", "homo_sapiens", "mus_musculus"],
                "default": "human",
            },
            "model": {
                "type": "string",
                "enum": ["borzoi", "catlas", "mpra-gosai", "decima"],
                "default": "mpra-gosai",
            },
            "celltypes": {
                "type": "array",
                "items": {"type": ["string", "integer"]},
                "description": "Celltype labels or model task indices.",
            },
            "aggregate_length": {
                "type": "string",
                "enum": ["sum", "mean", "max"],
                "default": "sum",
            },
            "checkpoint": {
                "type": "string",
                "default": "Genentech/decima-model",
                "description": "Decima only: HF repo or repo::filename.",
            },
            "checkpoint_filename": {
                "type": "string",
                "description": (
                    "Decima only: checkpoint file. Defaults to 'rep0.safetensors'; "
                    "'rep0.ckpt' is selectable but slower to deserialise."
                ),
            },
            "anchor_gene": {
                "type": "string",
                "description": (
                    "REQUIRED for model='decima'. Decima is gene-anchored: it "
                    "predicts the pseudobulk expression of this gene from its "
                    "524,288 bp window, with `sequence` spliced in. Pick a marker "
                    "gene for the target celltype (e.g. 'ALB' for hepatocyte). "
                    "~18.4k genes are modelled, not all of Ensembl."
                ),
            },
            "insert_offset_bp": {
                "type": "integer",
                "default": -10000,
                "description": (
                    "Decima only: signed offset of the spliced element from the "
                    "anchor gene TSS, in transcription orientation "
                    "(negative = upstream). Must land inside the 524,288 bp window."
                ),
            },
            "device": {
                "type": ["string", "integer"],
                "description": "cpu, cuda, cuda:N, or GPU index. Default: automatic for gReLU, CPU for Decima.",
            },
            "include_reference_delta": {
                "type": "boolean",
                "default": False,
                "description": (
                    "Decima only: also predict the unedited reference window and "
                    "report the delta, proving the splice changed the output."
                ),
            },
        },
        "required": ["sequence"],
    },
)
async def mammalian_predict_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_mammalian()
    model = mod._normalise_model(args.get("model", "mpra-gosai"))
    # Human Decima deliberately defaults to its CPU subprocess bridge. The
    # gReLU models retain scheduler routing; the worker honors device selection.
    if model == "decima" and str(args.get("device", "cpu")).lower() == "cpu":
        result = await asyncio.to_thread(mod.mammalian_predict, **args)
    else:
        result = await execute_with_slurm(
            "mammalian_predict", args,
            direct_handler=lambda name, payload: mod.mammalian_predict(**payload),
        )
    return _json_content(result)


# ---------------------------------------------------------------------------
# Optimization
# ---------------------------------------------------------------------------

_GRELU_OPTIMIZE_PAYLOAD_KEYS = {
    "device",
    "target_celltype",
    "off_target_celltypes",
    "start_sequence",
    "element_length",
    "element_window",
    "max_iterations",
    "objective",
    "seed",
    "output_csv",
    "batch_size",
    "num_workers",
    "verbose",
}


def _mammalian_to_grelu_optimize_payload(
    args: Dict[str, Any],
) -> Optional[Tuple[Dict[str, Any], Dict[str, Any]]]:
    """Return ``(grelu_payload, metadata)`` or ``None`` for non-gReLU models.

    The SDK wrapper owns validation/model aliases. We reuse its internal helpers
    here so the MCP path can route long gReLU optimization jobs through SLURM
    without adding a separate ``mammalian_optimize`` entry to the legacy SLURM
    tool runner registry.
    """
    mod = _get_mammalian()
    org = mod.normalise_mammalian_organism(args.get("organism", "human"))
    mdl = mod._normalise_model(args.get("model", "mpra-gosai"))

    if mdl == "decima" or mdl in mod.CENSUS_LIST_MODELS:
        return None

    mod._validate_model_organism(mdl, org)

    payload = {k: args[k] for k in _GRELU_OPTIMIZE_PAYLOAD_KEYS if k in args}
    payload["organism"] = mod.to_grelu_organism(org)
    payload["model"] = mdl

    metadata: Dict[str, Any] = {}
    if mdl == "borzoi":
        context_kwargs, construct_metadata = mod._prepare_borzoi_context_kwargs(
            org,
            start_sequence=args.get("start_sequence"),
            element_length=int(args.get("element_length", 200)),
            element_window=args.get("element_window"),
            insertion_site=args.get("insertion_site"),
            seed=args.get("seed"),
            fp_name=args.get("fp_name"),
            include_utr=bool(args.get("include_utr", False)),
        )
        payload.update(context_kwargs)
        metadata["construct"] = construct_metadata
    return payload, metadata


@tool(
    "mammalian_optimize",
    enrich_description(
        "Optimize a human or mouse CRE using mammalian gReLU models. Routes "
        "gReLU optimization through the existing SLURM path. Human Decima is "
        "prediction-only in v1 and raises a clear NotImplementedError",
        "mammalian_optimize",
        risk_tier="HIGH",
        when_to_use="Use for high-level human/mouse sequence optimization after resolving model and celltype labels",
    ),
    {
        "type": "object",
        "properties": {
            "device": {
                "type": ["string", "integer"],
                "description": (
                    'cpu, cuda, cuda:N, or GPU index. Default: automatic for gReLU, CPU for Decima.'
                ),
            },
            "target_celltype": {"type": ["string", "integer", "array"]},
            "organism": {
                "type": "string",
                "enum": ["human", "mouse", "homo_sapiens", "mus_musculus"],
                "default": "human",
            },
            "model": {
                "type": "string",
                "enum": ["borzoi", "catlas", "mpra-gosai", "decima"],
                "default": "mpra-gosai",
            },
            "off_target_celltypes": {"type": "array", "items": {"type": ["string", "integer"]}},
            "start_sequence": {"type": "string"},
            "element_length": {"type": "integer", "default": 200},
            "element_window": {"type": "array", "items": {"type": "integer"}},
            "max_iterations": {"type": "integer", "default": 100},
            "objective": {
                "type": "string", "default": "difference",
                "enum": ["difference", "fold_change", "log_gap"],
                "description": (
                    "difference: T - B on native model outputs; fold_change: T / B. "
                    "T=mean target, B=max off-target after length pooling. "
                    "log_gap is a deprecated difference alias, not a logarithm."
                ),
            },
            "seed": {"type": "integer"},
            "output_csv": {"type": "string"},
            "batch_size": {"type": "integer", "default": 64},
            "num_workers": {"type": "integer", "default": 2},
            "verbose": {"type": "boolean", "default": True},
            "insertion_site": {"type": "string"},
            "fp_name": {"type": "string"},
            "include_utr": {"type": "boolean", "default": False},
        },
        "required": ["target_celltype"],
    },
)
async def mammalian_optimize_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    routed = _mammalian_to_grelu_optimize_payload(args)
    if routed is None:
        # Let the SDK wrapper raise its explicit v1 error for Decima/invalid modes.
        mod = _get_mammalian()
        result = await asyncio.to_thread(mod.mammalian_optimize, **args)
        return _json_content(result)

    payload, metadata = routed
    result = await execute_with_slurm("grelu_optimize", payload)
    if metadata:
        result = dict(result)
        result.update(metadata)
    return _json_content(result)


# ---------------------------------------------------------------------------
# Known-CRE annotation
# ---------------------------------------------------------------------------

@tool(
    "mammalian_known_cres",
    enrich_description(
        "Fetch known mammalian CRE annotations near a gene from ENCODE SCREEN "
        "and/or NCBI RefSeq Functional Elements. Intervals are 1-based inclusive. "
        "Use each record's assembly when extracting sequence.",
        "mammalian_known_cres",
        risk_tier="LOW",
        when_to_use="Use before design when the user supplies a gene or wants endogenous CRE context",
    ),
    {
        "type": "object",
        "properties": {
            "gene_symbol": {"type": "string"},
            "species": {
                "type": "string",
                "enum": ["human", "mouse", "homo_sapiens", "mus_musculus"],
                "default": "human",
            },
            "sources": {"type": "array", "items": {"type": "string"}},
            "window_kb": {"type": "integer", "default": 100},
        },
        "required": ["gene_symbol"],
    },
)
async def mammalian_known_cres_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_mammalian()
    result = await asyncio.to_thread(mod.mammalian_known_cres, **args)
    return _json_content(result)


# ---------------------------------------------------------------------------
# Celltype listing / atlas fallback
# ---------------------------------------------------------------------------

@tool(
    "mammalian_list_celltypes",
    enrich_description(
        "List mammalian celltypes from CZ CELLxGENE Census or gReLU model task "
        "metadata. Use Census for tissue-level discovery and gReLU models for "
        "authoritative model task labels",
        "mammalian_list_celltypes",
        risk_tier="LOW",
        when_to_use="Use before mammalian_predict or mammalian_optimize to resolve target labels",
    ),
    {
        "type": "object",
        "properties": {
            "device": {
                "type": ["string", "integer"],
                "description": (
                    'cpu, cuda, cuda:N, or GPU index. Default: automatic for gReLU, CPU for Decima.'
                ),
            },
            "organism": {
                "type": "string",
                "enum": ["human", "mouse", "homo_sapiens", "mus_musculus"],
                "default": "human",
            },
            "model": {"type": "string", "default": "census"},
            "contains": {"type": "string"},
            "tissue": {"type": "string"},
            "assay": {"type": "string"},
            "max_rows": {"type": "integer", "default": 200},
            "use_tissue_general": {"type": "boolean", "default": True},
            "census_version": {"type": "string"},
        },
        "required": [],
    },
)
async def mammalian_list_celltypes_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_mammalian()
    result = await asyncio.to_thread(mod.mammalian_list_celltypes, **args)
    return _json_content(result)


# ---------------------------------------------------------------------------
# Server factory
# ---------------------------------------------------------------------------

def create_mammalian_server():
    """Create the mammalian MCP server with 4 high-level tools."""
    return create_sdk_mcp_server(
        "mammalian",
        version="1.0.0",
        tools=[
            mammalian_predict_mcp,
            mammalian_optimize_mcp,
            mammalian_known_cres_mcp,
            mammalian_list_celltypes_mcp,
        ],
    )


__all__ = [
    "create_mammalian_server",
    "mammalian_predict_mcp",
    "mammalian_optimize_mcp",
    "mammalian_known_cres_mcp",
    "mammalian_list_celltypes_mcp",
]
