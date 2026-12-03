"""
gReLU Tool Wrappers for Claude Agent SDK Integration.

Agent-facing wrapper around `agenticcre.tools.grelu_tools.GReLUTools`. Exposes
three tools for human + mouse enhancer design via the Genentech gReLU model zoo:

- `grelu_predict`: per-track activity prediction for one sequence
- `grelu_list_celltypes`: query the model's tasks DataFrame (celltypes/assays)
- `grelu_optimize`: ISM-based directed evolution against a `Specificity` objective
- `grelu_list_models`: every (model, organism) pair these tools accept

Built-in models:
- ("borzoi",     "human")  → Genentech/borzoi-model, human_rep0.ckpt
- ("borzoi",     "mouse")  → Genentech/borzoi-model, mouse_rep0.ckpt
- ("catlas",     "human")  → Genentech/human-atac-catlas-model
- ("mpra-gosai", "human")  → Genentech/human-mpra-gosai-2024-model (CODA replacement)

The `model` argument also accepts a checkpoint registered in
`configs/custom_models.yaml`. See `docs/reference/custom-models.md`.

See `docs/reference/grelu-doc.md` for the full reference.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple, Union

# Schema text shared with the MCP servers, so every `model` and `organism`
# field states the same rule. agenticcre.tools.custom_models imports nothing
# heavier than the standard library at module level.
from agenticcre.tools.custom_models import (  # noqa: F401
    MODEL_ARG_DESCRIPTION,
    ORGANISM_ARG_DESCRIPTION,
)

# Singleton dict: (model, organism, resolved device) -> GReLUTools instance
_tools_instances: Dict[Tuple[str, str, Union[str, int]], Any] = {}


def get_grelu_tools_instance(
    model: str = "mpra-gosai",
    organism: str = "human",
    device: Optional[Union[str, int]] = None,
) -> Any:
    """Get or create a model on the requested device, resolved on this host."""
    from agenticcre.tools.grelu_tools import resolve_grelu_device

    device = resolve_grelu_device(device)
    key = (model, organism, device)
    if key not in _tools_instances:
        from agenticcre.tools.grelu_tools import GReLUTools

        _tools_instances[key] = GReLUTools(
            model=model, organism=organism, device=device
        )
    return _tools_instances[key]


def reset_grelu_tools_instances():
    """Reset all GReLUTools singletons (useful for testing)."""
    _tools_instances.clear()


# =============================================================================
# TOOL FUNCTIONS
# =============================================================================

def grelu_predict(
    sequence: str,
    organism: str = "human",
    model: str = "mpra-gosai",
    celltypes: Optional[List[Union[str, int]]] = None,
    aggregate_length: str = "sum",
    device: Optional[Union[str, int]] = None,
) -> Dict[str, Any]:
    """Predict regulatory activity for a DNA sequence using a gReLU model.

    Args:
        sequence: DNA sequence. For short-window models (mpra-gosai, catlas)
            pass the element (e.g., 200bp). For Borzoi (524kb context) the
            sequence must already be wrapped in genomic flanks — use the
            construct registry (AAVS1 for human, Rosa26 for mouse) to build
            the full-length input before calling this tool.
        device: CPU, CUDA index/name, or None for automatic selection on the execution host.
        organism: "human" or "mouse".
        model: "borzoi", "catlas", or "mpra-gosai". See module docstring
            for supported (model, organism) pairs.
        celltypes: optional list of celltype names (substring-matched against
            the model's tasks DataFrame) or integer track indices. If None,
            only summary statistics across all tracks are returned.
        aggregate_length: how to collapse the length axis per-track
            ("sum" | "mean" | "max"). Default "sum".

    Returns:
        {
            "model": ..., "organism": ..., "total_tracks": int,
            "aggregate_length": str,
            "provenance": {"source": ..., "registry_key": "<model>/<organism>",
                           # the fields below depend on "source":
                           #   huggingface -> "repo_id", "filename"
                           #   checkpoint  -> "path"
                           #   factory     -> "factory" (+ "tasks_csv" if set)
                           "model_task_count": int, "module_file": ...},
            "summary": {"mean": ..., "max": ..., "min": ..., "std": ...},
            "filtered": {track_label: value, ...},  # only if celltypes given
            "filtered_indices": [int, ...],
            # Present ONLY when some celltype query matched no track:
            "unresolved_celltypes": [str, ...],
            "celltype_coverage_note": str,
        }

        READ ``unresolved_celltypes`` WHENEVER YOU PASS ``celltypes``. A query
        that matches no track no longer aborts the call: the labels that did
        resolve are scored and the rest are listed here, with
        ``celltype_coverage_note`` saying what that means. ``filtered`` is then
        NOT the panel you asked for, so do not report specificity, off-target
        activity or a count of cell types checked over it without first
        resolving or excluding the missing labels. A call where NOTHING
        resolves still raises. ``total_tracks`` always equals the model's task
        count: the task axis is resolved against it, and a prediction block
        that matches no axis raises instead of returning a pooled score for the
        wrong quantity.
    """
    tools = get_grelu_tools_instance(model=model, organism=organism, device=device)
    return tools.predict_activity(
        sequence=sequence,
        celltypes=celltypes,
        aggregate_length=aggregate_length,
    )


def grelu_list_celltypes(
    organism: str = "human",
    model: str = "mpra-gosai",
    contains: Optional[str] = None,
    assay: Optional[str] = None,
    max_rows: int = 200,
    device: Optional[Union[str, int]] = None,
) -> Dict[str, Any]:
    """List / filter the tasks (celltypes / tracks) available in a gReLU model.

    Args:
        device: CPU, CUDA index/name, or None for automatic selection on the execution host.
        organism: "human" or "mouse".
        model: "borzoi", "catlas", or "mpra-gosai".
        contains: optional substring query; matched case-insensitively across
            all string-valued columns of the tasks DataFrame (sample, name,
            description, assay, etc.).
        assay: optional substring filter on the "assay" column (when present).
        max_rows: cap on the number of tracks returned (default 200).

    Returns:
        {
            "model": ..., "organism": ..., "description": ...,
            "total_tracks": int, "filtered_count": int,
            "returned_count": int, "max_rows": int, "truncated": bool,
            "columns": [...], "tracks": [{...}, ...],
            "truncation_note": str,  # present only when truncated is True
        }

        ``filtered_count`` counts the matches; ``returned_count`` counts the
        rows actually in ``tracks``. When ``truncated`` is True the two differ
        and ``tracks`` is a partial list. Never conclude that a track type is
        absent from the model from a truncated payload: raise ``max_rows`` or
        narrow ``contains`` / ``assay`` first.
    """
    tools = get_grelu_tools_instance(model=model, organism=organism, device=device)
    return tools.list_celltypes(contains=contains, assay=assay, max_rows=max_rows)


def grelu_list_models() -> Dict[str, Any]:
    """List every (model, organism) pair the gReLU tools accept.

    Reads the four built-in entries and whatever is registered in the
    custom-model config. Loads no weights and touches no network.

    Returns:
        {
            "models": [{"model", "organism", "builtin", "source",
                        "description", "genome", "seq_len",
                        "needs_insertion_site", ...}, ...],
            "builtin_count": int, "custom_count": int,
            "custom_config": str | None,   # the YAML file that was read
            "dispatcher_names": [str, ...] # names for predict_activity etc.
        }
    """
    from agenticcre.tools.custom_models import (
        GRELU_DISPATCHER_PREFIX,
        config_source,
        list_all_models,
    )

    models = list_all_models()
    return {
        "models": models,
        "builtin_count": sum(1 for entry in models if entry.get("builtin")),
        "custom_count": sum(1 for entry in models if not entry.get("builtin")),
        "custom_config": config_source(),
        "dispatcher_names": sorted(
            {f"{GRELU_DISPATCHER_PREFIX}{entry['model']}" for entry in models}
        ),
        "note": (
            "Pass 'model' to grelu_predict / grelu_optimize / "
            "grelu_list_celltypes. Pass the matching dispatcher name to "
            "predict_activity / optimize_sequence / list_celltypes. Zebrafish "
            "Decima is a separate backend, reached with model='decima' or "
            "'daniodecima'."
        ),
    }


def grelu_optimize(
    target_celltype: Union[str, List[Union[str, int]]],
    organism: str = "human",
    model: str = "mpra-gosai",
    off_target_celltypes: Optional[List[Union[str, int]]] = None,
    start_sequence: Optional[str] = None,
    element_length: int = 200,
    element_window: Optional[List[int]] = None,
    max_iterations: int = 100,
    objective: str = "difference",
    seed: Optional[int] = None,
    output_csv: Optional[str] = None,
    batch_size: int = 64,
    num_workers: int = 2,
    verbose: bool = True,
    device: Optional[Union[str, int]] = None,
) -> Dict[str, Any]:
    """Optimize a DNA sequence for cell-type specificity via ISM directed evolution.

    Runs `grelu.design.evolve(method="ism")` under the hood with a `Specificity`
    prediction transform. The trajectory CSV is written in the same schema as
    our Decima ISM (target_mean / background_mean / specificity columns) so
    the multi-seed ISM viewer (`agenticcre seeds-demo`) works out-of-the-box.

    Args:
        target_celltype: string (substring query) or list thereof, or integer
            track indices. Tracks are resolved via the model's tasks DataFrame.
        device: CPU, CUDA index/name, or None for automatic selection on the execution host.
        organism: "human" or "mouse".
        model: "borzoi", "catlas", or "mpra-gosai". For Borzoi, the
            `start_sequence` must be a pre-constructed 524kb sequence — wrap a
            200bp element in AAVS1 (human) or Rosa26 (mouse) flanks via the
            construct registry before calling this tool.
        off_target_celltypes: celltypes to minimize. If None, defaults to
            every non-target track. Provide an explicit list for tighter
            specificity (e.g., only the cell types you care about
            de-prioritizing).
        start_sequence: seed DNA string. Random if None.
        element_length: mutable window length (default 200). Ignored if
            `element_window` is given.
        element_window: explicit [start, end] (exclusive) positions that ISM
            is allowed to mutate. If None, a central window of `element_length`
            is used.
        max_iterations: ISM rounds (default 100).
        objective: "difference" (default): T - B on native model outputs,
            where T is the mean target and B the maximum off-target after
            summing length bins. "fold_change" computes T / B on that same
            scale; it is not an expression fold change for signed MPRA log2FC.
            Legacy "log_gap" is a deprecated alias for "difference", with
            unchanged scores and explicit requested/resolved provenance. No
            extra logarithm is applied, including for signed/zero MPRA outputs.
            T and B are aggregates, not necessarily means: `on_aggfunc` /
            `off_aggfunc` on `GReLUTools.optimize_sequence` set them, default
            "mean" / "max". This wrapper does not forward those arguments yet,
            so a call through it always runs the default pair. The result dict
            and the trajectory CSV name the pair either way.
        seed: torch seed for reproducibility.
        output_csv: trajectory CSV path. Auto-named if None.
        batch_size, num_workers: passed to `grelu.design.evolve`.
        verbose: print progress.

    Returns:
        {
            "best_sequence": str, "best_score": float, "best_iteration": int,
            "target_mean_final": float, "background_mean_final": float,
            # The two values above are aggregates; these name the functions
            # that produced them.
            "on_aggfunc": str, "off_aggfunc": str,
            # "explicit" when off_target_celltypes was given, otherwise
            # "all_other_tracks" - an implicit background that can be
            # degenerate on a many-track model.
            "off_target_source": str,
            "batch_size_requested": int, "batch_size_effective": int,
            "num_iterations": int,  # executed mutation rounds (seed is round 0)
            "max_iterations": int, "requested_max_iterations": int,
            "objective": str, "output_csv": str,
            "time_elapsed": float, "model": str, "organism": str,
            "target_indices": [...], "off_target_indices": [...]
        }
    """
    # Normalize target_celltype to a list
    if isinstance(target_celltype, (str, int)):
        target_celltypes = [target_celltype]
    else:
        target_celltypes = list(target_celltype)

    tools = get_grelu_tools_instance(model=model, organism=organism, device=device)

    # Normalize element_window
    window_tuple = None
    if element_window is not None:
        if len(element_window) != 2:
            raise ValueError(
                f"element_window must be [start, end] (length 2); got {element_window}"
            )
        window_tuple = (int(element_window[0]), int(element_window[1]))

    result = tools.optimize_sequence(
        target_celltypes=target_celltypes,
        off_target_celltypes=off_target_celltypes,
        start_sequence=start_sequence,
        element_length=element_length,
        element_window=window_tuple,
        max_iterations=max_iterations,
        objective=objective,
        seed=seed,
        output_csv=output_csv,
        batch_size=batch_size,
        num_workers=num_workers,
        verbose=verbose,
    )
    return result


# =============================================================================
# TOOL SCHEMAS
# =============================================================================

GRELU_TOOL_SCHEMAS: List[Dict[str, Any]] = [
    {
        "name": "grelu_predict",
        "description": (
            "Predict regulatory activity for a DNA sequence using a gReLU model "
            "(Borzoi human/mouse, ATAC-CATlas human, or MPRA-Gosai human). Returns "
            "per-celltype activity scores and summary statistics. For Borzoi, the "
            "input sequence must be 524kb (use the construct registry to wrap a "
            "200bp element in AAVS1/Rosa26 flanks first)."
        ),
        "input_schema": {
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
                        "DNA sequence. For mpra-gosai / catlas, this is the element "
                        "itself (~200bp). For borzoi, this must be the full 524kb "
                        "context around the element."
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
                        "Optional list of celltype names (substring matched against "
                        "the model's tasks metadata) or integer track indices. If "
                        "omitted, only summary stats are returned."
                    ),
                },
                "aggregate_length": {
                    "type": "string",
                    "enum": ["sum", "mean", "max"],
                    "default": "sum",
                    "description": "How to collapse the length axis per track.",
                },
            },
            "required": ["sequence"],
        },
    },
    {
        "name": "grelu_list_celltypes",
        "description": (
            "List / filter available celltypes (tracks) in a gReLU model. Use this "
            "BEFORE grelu_optimize to discover exact track names — the model's "
            "tasks DataFrame is authoritative. Supports substring search."
        ),
        "input_schema": {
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
                        "Case-insensitive substring matched across all string "
                        "columns of the tasks DataFrame (e.g., 'hepato', 'T cell')."
                    ),
                },
                "assay": {
                    "type": "string",
                    "description": (
                        "Optional filter on the 'assay' column, e.g., 'RNA', 'ATAC', "
                        "'CAGE'. Only meaningful for Borzoi."
                    ),
                },
                "max_rows": {
                    "type": "integer",
                    "default": 200,
                    "description": "Cap on returned rows.",
                },
            },
            "required": [],
        },
    },
    {
        "name": "grelu_optimize",
        "description": (
            "Optimize a DNA sequence for cell-type specificity using ISM-based "
            "directed evolution against a gReLU model. Objective is 'difference' "
            "(default): mean_on - max_off on native model outputs, or 'fold_change' "
            "(native-scale division). 'log_gap' is a deprecated difference alias, "
            "not a logarithm. Signed MPRA log2FC is never logged again. Writes "
            "a trajectory CSV compatible with the agenticCRE ISM viewer. For "
            "Borzoi, pre-wrap the element in AAVS1/Rosa26 flanks before calling."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "device": {
                    "type": ["string", "integer"],
                    "description": (
                        'cpu, cuda, cuda:N, or GPU index; omitted selects CUDA 0 when available, otherwise CPU.'
                    ),
                },
                "target_celltype": {
                    "type": ["string", "array"],
                    "items": {"type": ["string", "integer"]},
                    "description": (
                        "Target celltype(s) to maximize. String substring queries "
                        "are matched against the model's tasks DataFrame. Pass a "
                        "list of strings/indices for multi-track targets."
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
                "off_target_celltypes": {
                    "type": "array",
                    "items": {"type": ["string", "integer"]},
                    "description": (
                        "Celltypes to minimize. If omitted, every non-target track "
                        "is treated as off-target."
                    ),
                },
                "start_sequence": {
                    "type": "string",
                    "description": "Seed DNA sequence. Random if omitted.",
                },
                "element_length": {
                    "type": "integer",
                    "default": 200,
                    "description": "Mutable window length. Ignored if element_window given.",
                },
                "element_window": {
                    "type": "array",
                    "items": {"type": "integer"},
                    "description": "Explicit [start, end] mutable positions.",
                },
                "max_iterations": {
                    "type": "integer",
                    "default": 100,
                    "description": "Number of ISM rounds.",
                },
                "objective": {
                    "type": "string",
                    "enum": ["difference", "fold_change", "log_gap"],
                    "default": "difference",
                },
                "seed": {
                    "type": "integer",
                    "description": "Torch seed for reproducibility.",
                },
                "output_csv": {
                    "type": "string",
                    "description": "Trajectory CSV path. Auto-named if omitted.",
                },
            },
            "required": ["target_celltype"],
        },
    },
    {
        "name": "grelu_list_models",
        "description": (
            "List every (model, organism) pair the gReLU tools accept: the four "
            "built-in checkpoints plus anything registered in "
            "configs/custom_models.yaml. Loads no weights. Call this when you "
            "need a model other than borzoi, catlas or mpra-gosai, or to check "
            "which organism a model covers."
        ),
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
]


# =============================================================================
# DISPATCHER
# =============================================================================

TOOL_FUNCTIONS = {
    "grelu_predict": grelu_predict,
    "grelu_list_celltypes": grelu_list_celltypes,
    "grelu_optimize": grelu_optimize,
    "grelu_list_models": grelu_list_models,
}


def handle_tool_call(tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
    """Dispatch a gReLU tool call."""
    if tool_name not in TOOL_FUNCTIONS:
        return {
            "error": f"Unknown tool: {tool_name}. "
            f"Available: {list(TOOL_FUNCTIONS.keys())}",
            "tool_name": tool_name,
        }
    try:
        return TOOL_FUNCTIONS[tool_name](**tool_input)
    except Exception as e:
        return {
            "error": str(e),
            "tool_name": tool_name,
            "tool_input": tool_input,
        }


def get_tool_schemas() -> List[Dict[str, Any]]:
    """Get all gReLU tool schemas."""
    return GRELU_TOOL_SCHEMAS


def get_available_tool_names() -> List[str]:
    """Get available gReLU tool names."""
    return list(TOOL_FUNCTIONS.keys())
