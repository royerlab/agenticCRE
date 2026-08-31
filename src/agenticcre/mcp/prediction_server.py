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
import inspect
import json
import os
import warnings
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

_CARGO_SEQ_DESCRIPTION = (
    "Cargo sequence appended after the enhancer element. The default (omit "
    "this argument) builds the real-reporter scaffold: a fluorescent-protein "
    "transcript behind a minimal promoter. Passing ANY explicit value here "
    "-- including an empty string -- drops the minimal promoter and reverts "
    "to the legacy EBFP-at-TSS scaffold. Scores under the two scaffolds "
    "differ by roughly 10x and are not comparable; do not pass this unless "
    "you mean to change the scaffold."
)


@tool(
    "decima_predict",
    enrich_description(
        "Predict regulatory activity of a DNA sequence across every Decima "
        "output head. A head is one (cell type, timepoint) pairing, so the "
        "head count is NOT a cell-type count: the Zebrahub checkpoint has "
        "304 heads spanning 154 cell-type labels. Returns aggregate "
        "statistics (mean, max, min, std); pass target_celltype to also get "
        "target_mean, background_mean and log_gap",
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
                "description": _CARGO_SEQ_DESCRIPTION,
            },
            "target_celltype": {
                "type": "string",
                "description": (
                    "Target cell-type label (e.g. 'midbrain hindbrain boundary'). "
                    "When set, heads are split into target vs background and the "
                    "reply gains target_count, background_count, target_mean, "
                    "background_mean and log_gap. Omit for aggregate stats only. "
                    "Get exact labels from decima_list_celltypes."
                ),
            },
            "timepoint": {
                "type": "string",
                "default": "16hpf",
                "description": (
                    "Timepoint used to split target from background when "
                    "target_celltype is set. The vocabulary is checkpoint-"
                    "specific; if the target set comes back empty, treat the "
                    "timepoint as out of vocabulary and confirm it with "
                    "decima_list_celltypes."
                ),
            },
            "return_full": {
                "type": "boolean",
                "default": False,
                "description": (
                    "Include the full per-head prediction array. Large -- "
                    "prefer target_celltype for a target-vs-background readout."
                ),
            },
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
                "description": (
                    "Developmental timepoint (e.g., '16hpf', '24hpf'). The "
                    "vocabulary is checkpoint-specific; if the target set "
                    "comes back empty, treat the timepoint as out of "
                    "vocabulary rather than as a checkpoint with no cell "
                    "types."
                ),
                "default": "16hpf",
            },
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
# Role-agnostic dispatchers (D-1: predict_activity, filter_celltypes,
# list_celltypes)
# ---------------------------------------------------------------------------
#
# These are thin dispatchers over Decima (zebrafish) and gReLU (human/mouse).
# The ``model`` arg picks the underlying function. They reuse the existing
# implementation modules — no duplicated logic.


_GRELU_MODELS = {
    "grelu-borzoi": "borzoi",
    "grelu-catlas": "catlas",
    "grelu-mpra-gosai": "mpra-gosai",
}

# Hints for a kwarg that the schema allows but the selected model's function
# does not accept. Without them the splat below raises a bare ``TypeError``
# whose text is handed back as the tool's ONLY output, and an agent reads
# "decima_predict() got an unexpected keyword argument 'celltypes'" as a
# property of the oracle instead of as a caller error it could correct.
_DECIMA_ARG_HINTS = {
    "celltypes": (
        "'celltypes' is gReLU-only. For Decima per-celltype numbers pass "
        "target_celltype='<label>' (with timepoint=) to get target_mean, "
        "background_mean and log_gap, or return_full=true for the full "
        "per-head array."
    ),
    "target_celltypes": (
        "Use the singular target_celltype='<label>' -- one label, not a list."
    ),
    "contains": (
        "'contains' is gReLU-only. Decima returns every label at the timepoint; "
        "filter the returned list yourself."
    ),
    "assay": "'assay' is gReLU-only (Borzoi track metadata).",
    "max_rows": "'max_rows' is gReLU-only.",
    "organism": "'organism' is gReLU-only; Decima is zebrafish-only.",
    "aggregate_length": "'aggregate_length' is gReLU-only.",
}

_GRELU_ARG_HINTS = {
    "target_celltype": (
        "'target_celltype' is Decima-only. For gReLU pass "
        "celltypes=['<name>', ...] or contains='<substring>'."
    ),
    "timepoint": "'timepoint' is Decima-only; gReLU tracks carry no timepoint axis.",
    "cargo_seq": "'cargo_seq' is Decima-only.",
}

_KEYWORD_KINDS = (
    inspect.Parameter.POSITIONAL_OR_KEYWORD,
    inspect.Parameter.KEYWORD_ONLY,
)


def _check_kwargs(
    fn: Any,
    payload: Dict[str, Any],
    model: str,
    hints: Dict[str, str],
    schema_props: Any = (),
) -> None:
    """Reject a kwarg the target function cannot accept, or a required one it
    is missing, loudly and usefully.

    ``payload`` is splatted into ``fn``, so an unknown key raises a bare
    ``TypeError`` and a missing required key raises another -- both would
    otherwise reach the agent as the tool's ONLY output, inside an
    otherwise-ok=true result. Bind the payload against the real signature and
    convert either failure into the same ValueError.

    The printed "accepts" list is filtered to ``schema_props`` -- the
    CALLING tool's own declared properties -- not the full callee signature.
    The full signature includes ``legacy_scaffold`` / ``insertion_site`` /
    ``fp_name`` / ``include_utr``, none declared on any dispatcher schema;
    printing them hands the agent a "fix" that silently flips the scored
    construct across a ~10x scaffold gap (legacy_scaffold, any explicit
    cargo_seq) or always raises (fp_name, because decima_tools.py:241
    rejects fp_name whenever cargo_seq is truthy and its default is truthy).
    This filtering is display-only: whether a key is UNKNOWN is still judged
    against the full callee signature, so nothing that worked before stops
    working.

    A ``**kwargs``-style callable (e.g. an unpatched test double) accepts
    anything, so skip it -- this is also why a MagicMock must never stand in
    for the function under test here: its signature is ``(*args, **kwargs)``
    and would silently bypass the guard.
    """
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):  # uninspectable callable
        return
    params = sig.parameters
    if any(p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values()):
        return
    try:
        sig.bind(**payload)
        return
    except TypeError as exc:
        # ``except ... as exc`` unbinds ``exc`` once the block exits (a
        # well-known Python gotcha) -- keep the original error under a name
        # that survives, so the "else" branch below can still report it.
        original_exc = exc

    accepted_full = sorted(name for name, p in params.items() if p.kind in _KEYWORD_KINDS)
    unknown = sorted(k for k in payload if k not in accepted_full)
    missing = sorted(
        name
        for name, p in params.items()
        if p.kind in _KEYWORD_KINDS
        and p.default is inspect.Parameter.empty
        and name not in payload
    )
    advertised = sorted(name for name in accepted_full if name in schema_props)

    if unknown:
        msg = (
            f"Error: unexpected keyword argument(s) {unknown} for "
            f"model={model!r}: {getattr(fn, '__name__', 'the target function')} "
            f"accepts {advertised}."
        )
        for key in unknown:
            if key in hints:
                msg += " " + hints[key]
    elif missing:
        msg = (
            f"Error: missing required argument(s) {missing} for "
            f"model={model!r}: {getattr(fn, '__name__', 'the target function')} "
            f"requires {missing}."
        )
    else:  # bind() failed for a reason not covered above (e.g. duplicate arg)
        msg = f"Error: unexpected keyword argument or call error -- {original_exc}"
    raise ValueError(msg) from original_exc


def _decima_scaffold_note(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Report which reporter scaffold decima_predict actually built for a
    prediction call, derived from the request args using the SAME rule as
    decima_tools.py:251-262 (that file is out of scope for this defect --
    D06 owns it -- this mirrors its public rule, it does not read private
    state). Without this, a score is not attributable across the ~10x gap
    between the real-reporter and legacy scaffolds.
    """
    try:
        from agenticcre.sdk.tools.decima_tools import EBFP_CARGO_SEQ

        fp_name = payload.get("fp_name")
        cargo_seq = payload.get("cargo_seq", EBFP_CARGO_SEQ)
        legacy_scaffold = bool(payload.get("legacy_scaffold", False))
        explicit_cargo = fp_name is not None or cargo_seq != EBFP_CARGO_SEQ
        note: Dict[str, Any] = {"insertion_site": payload.get("insertion_site")}
        if legacy_scaffold or explicit_cargo:
            note["scaffold"] = "legacy_ebfp_at_tss"
            note["minimal_promoter_present"] = False
            note["cargo_length"] = len(cargo_seq) if cargo_seq else 0
        else:
            from agenticcre.construct import build_scaffold

            scaffold = build_scaffold()
            note["scaffold"] = "real_reporter_mNeonGreen_minP"
            note["minimal_promoter_present"] = bool(scaffold.minimal_promoter_seq)
            note["cargo_length"] = len(scaffold.transcript_body)
        return note
    except Exception:  # provenance reporting must never break a prediction
        return {}


def _stamp_decima_checkpoint(result: Any, model: str) -> Any:
    """Name the Decima checkpoint that actually answered.

    ``model='decima'`` and ``model='daniodecima'`` reach the same function and
    the same weights: the checkpoint comes from the ``decima_checkpoint``
    path entry, never from the ``model`` value. Report a stable identity by
    default (the checkpoint directory's basename) so a score is attributable
    to a checkpoint instead of to the alias the caller happened to type.

    The full resolved path is NOT stamped by default: it is a machine-
    specific path that names a third party (see ``paths.py``'s
    ``decima_checkpoint`` key), and this repo is public-bound. Set
    ``AGENTICCRE_STAMP_CHECKPOINT_PATH=1`` to opt into the absolute path for
    local debugging.
    """
    if not isinstance(result, dict):
        return result
    out = dict(result)
    checkpoint = None
    try:
        from agenticcre.data import paths

        checkpoint = paths.resolve("decima_checkpoint")
    except Exception:  # provenance reporting must never break a prediction
        checkpoint = None
    if checkpoint:
        out["decima_checkpoint_basename"] = os.path.basename(str(checkpoint).rstrip("/"))
        if os.environ.get("AGENTICCRE_STAMP_CHECKPOINT_PATH") == "1":
            out["decima_checkpoint_path"] = checkpoint
    else:
        out["decima_checkpoint_basename"] = None
    if model == "daniodecima":
        out["model_arg_note"] = (
            "model='daniodecima' is an accepted alias that selects nothing. The "
            "weights and cell-type vocabulary come from the resolved "
            "decima_checkpoint above, not from this value. Cite the checkpoint, "
            "not the model= value."
        )
    return out


def _dispatch_predict(args: Dict[str, Any]) -> Dict[str, Any]:
    """Core dispatch for predict_activity (sync, called via to_thread)."""
    model = args.get("model", "decima")
    payload = {k: v for k, v in args.items() if k != "model"}

    if model in ("decima", "daniodecima"):
        # Both aliases hit the same weights; the checkpoint comes from the
        # decima_checkpoint path entry, so stamp it (and the scoring
        # scaffold) onto the reply.
        fn = _get_decima().decima_predict
        _check_kwargs(
            fn, payload, model, _DECIMA_ARG_HINTS, predict_activity_mcp.input_schema["properties"]
        )
        result = _stamp_decima_checkpoint(fn(**payload), model)
        if isinstance(result, dict):
            result.update(_decima_scaffold_note(payload))
        return result
    if model in _GRELU_MODELS:
        payload["model"] = _GRELU_MODELS[model]
        fn = _get_grelu().grelu_predict
        _check_kwargs(
            fn, payload, model, _GRELU_ARG_HINTS, predict_activity_mcp.input_schema["properties"]
        )
        return fn(**payload)
    raise ValueError(
        f"Unknown model={model!r}. Choices: 'decima', 'daniodecima', "
        f"'grelu-borzoi', 'grelu-catlas', 'grelu-mpra-gosai'."
    )


def _dispatch_filter_celltypes(args: Dict[str, Any]) -> Dict[str, Any]:
    """Core dispatch for filter_celltypes."""
    model = args.get("model", "decima")
    payload = {k: v for k, v in args.items() if k != "model"}

    if model in ("decima", "daniodecima"):
        fn = _get_decima().decima_filter_tasks
        _check_kwargs(
            fn, payload, model, _DECIMA_ARG_HINTS, filter_celltypes_mcp.input_schema["properties"]
        )
        return _stamp_decima_checkpoint(fn(**payload), model)
    if model in _GRELU_MODELS:
        # gReLU surfaces filtering through list_celltypes(contains=...)
        # which returns the filtered tracks subset. Map there.
        payload["model"] = _GRELU_MODELS[model]
        fn = _get_grelu().grelu_list_celltypes
        _check_kwargs(
            fn, payload, model, _GRELU_ARG_HINTS, filter_celltypes_mcp.input_schema["properties"]
        )
        return fn(**payload)
    raise ValueError(
        f"Unknown model={model!r}. Choices: 'decima', 'daniodecima', "
        f"'grelu-borzoi', 'grelu-catlas', 'grelu-mpra-gosai'."
    )


def _dispatch_list_celltypes(args: Dict[str, Any]) -> Dict[str, Any]:
    """Core dispatch for list_celltypes."""
    model = args.get("model", "decima")
    payload = {k: v for k, v in args.items() if k != "model"}

    if model in ("decima", "daniodecima"):
        fn = _get_decima().decima_list_celltypes
        _check_kwargs(
            fn, payload, model, _DECIMA_ARG_HINTS, list_celltypes_mcp.input_schema["properties"]
        )
        return _stamp_decima_checkpoint(fn(**payload), model)
    if model in _GRELU_MODELS:
        payload["model"] = _GRELU_MODELS[model]
        fn = _get_grelu().grelu_list_celltypes
        _check_kwargs(
            fn, payload, model, _GRELU_ARG_HINTS, list_celltypes_mcp.input_schema["properties"]
        )
        return fn(**payload)
    raise ValueError(
        f"Unknown model={model!r}. Choices: 'decima', 'daniodecima', "
        f"'grelu-borzoi', 'grelu-catlas', 'grelu-mpra-gosai'."
    )


@tool(
    "predict_activity",
    enrich_description(
        "Predict regulatory activity for a DNA sequence using the "
        "selected oracle model. Dispatches to Decima for zebrafish "
        "(``model='decima'`` or ``'daniodecima'``) or to gReLU for "
        "human/mouse (``model='grelu-borzoi' | 'grelu-catlas' | "
        "'grelu-mpra-gosai'``). Returns summary statistics plus model-"
        "specific output keys",
        "predict_activity",
        when_to_use="Use as the default predictor; pick the right model via the model= kwarg",
    ),
    {
        "type": "object",
        "properties": {
            "sequence": {
                "type": "string",
                "description": "DNA sequence (ATCG only).",
            },
            "model": {
                "type": "string",
                "enum": [
                    "decima", "daniodecima",
                    "grelu-borzoi", "grelu-catlas", "grelu-mpra-gosai",
                ],
                "default": "decima",
                "description": (
                    "Which oracle to call. ``decima``/``daniodecima`` -> "
                    "Decima (zebrafish). Both aliases hit the SAME weights: "
                    "the checkpoint comes from the decima_checkpoint path "
                    "entry, not from this value, and the reply reports the "
                    "resolved checkpoint's basename so scores stay "
                    "attributable. ``grelu-*`` -> gReLU human/mouse zoo. "
                    "Borzoi requires 524kb input; catlas/mpra-gosai work on "
                    "200bp directly."
                ),
            },
            "cargo_seq": {
                "type": "string",
                "description": "Decima only: " + _CARGO_SEQ_DESCRIPTION,
            },
            "target_celltype": {
                "type": "string",
                "description": (
                    "Decima only: target cell-type label (e.g. 'midbrain "
                    "hindbrain boundary'). When set, heads are split into "
                    "target vs background and the reply gains target_count, "
                    "background_count, target_mean, background_mean and "
                    "log_gap. This is how you get a per-celltype readout "
                    "from Decima; omit it and you get aggregate stats only. "
                    "Get exact labels from list_celltypes."
                ),
            },
            "timepoint": {
                "type": "string",
                "default": "16hpf",
                "description": (
                    "Decima only: timepoint used to split target from "
                    "background when target_celltype is set. The vocabulary "
                    "is checkpoint-specific; if the target set comes back "
                    "empty, treat the timepoint as out of vocabulary and "
                    "confirm it with list_celltypes."
                ),
            },
            "return_full": {
                "type": "boolean",
                "default": False,
                "description": (
                    "Decima only: include the full per-head prediction "
                    "array. Large -- prefer target_celltype for a "
                    "target-vs-background readout."
                ),
            },
            "organism": {
                "type": "string",
                "enum": ["human", "mouse"],
                "default": "human",
                "description": "gReLU only: pick organism for borzoi.",
            },
            "celltypes": {
                "type": "array",
                "items": {"type": ["string", "integer"]},
                "description": (
                    "gReLU only: celltype name queries (substring) or "
                    "integer track indices. Decima REJECTS this key -- use "
                    "target_celltype instead."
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
    result = await asyncio.to_thread(_dispatch_predict, args)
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
            "model": {
                "type": "string",
                "enum": [
                    "decima", "daniodecima",
                    "grelu-borzoi", "grelu-catlas", "grelu-mpra-gosai",
                ],
                "default": "decima",
            },
            "target_celltype": {
                "type": "string",
                "description": (
                    "Decima only. REQUIRED when model is 'decima' or "
                    "'daniodecima' -- decima_filter_tasks has no default for "
                    "it and the call is rejected without it. REJECTED for "
                    "every grelu-* model, which filters with contains= "
                    "instead. Because the requirement depends on model, it "
                    "cannot be declared in the schema's flat `required` list; "
                    "the runtime guard in _dispatch_filter_celltypes enforces "
                    "it per model."
                ),
            },
            "timepoint": {
                "type": "string",
                "default": "16hpf",
                "description": (
                    "Decima only: developmental timepoint. The vocabulary is "
                    "checkpoint-specific; if the returned celltype list "
                    "comes back empty, treat the timepoint as out of "
                    "vocabulary rather than as a checkpoint with no cell "
                    "types."
                ),
            },
            "organism": {
                "type": "string",
                "enum": ["human", "mouse"],
                "default": "human",
                "description": "gReLU only: organism.",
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
        # target_celltype is required for Decima and REJECTED for every
        # grelu-* model, so it cannot go in this flat list: declaring it here
        # told an agent reading the schema to supply a key the gReLU branch of
        # _dispatch_filter_celltypes then refuses ("'target_celltype' is
        # Decima-only"), which spends a turn on a schema-mandated error. The
        # model-conditional requirement is stated on target_celltype's own
        # description, and the runtime guard is what enforces it. See A1 in the
        # D05 ruling, and the principal's correction to it.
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
            "model": {
                "type": "string",
                "enum": [
                    "decima", "daniodecima",
                    "grelu-borzoi", "grelu-catlas", "grelu-mpra-gosai",
                ],
                "default": "decima",
            },
            "timepoint": {
                "type": "string",
                "default": "16hpf",
                "description": (
                    "Decima only: developmental timepoint. The vocabulary is "
                    "checkpoint-specific; if the returned celltype list "
                    "comes back empty, treat the timepoint as out of "
                    "vocabulary rather than as a checkpoint with no cell "
                    "types."
                ),
            },
            "organism": {
                "type": "string",
                "enum": ["human", "mouse"],
                "default": "human",
                "description": "gReLU only: organism.",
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

    Tools (8): 3 Decima (zebrafish) + 2 gReLU (human + mouse) +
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
            predict_activity_mcp,
            filter_celltypes_mcp,
            list_celltypes_mcp,
        ],
    )
