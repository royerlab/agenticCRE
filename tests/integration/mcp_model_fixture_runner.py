"""Offline backend fixtures for model MCP stdio acceptance tests.

Only SDK and execution boundaries are replaced. The production runner creates
the actual servers, schemas, handlers and MCP transport in this child process.
These sentinels make no claim about scientific inference or model accuracy.
"""

import sys
from inspect import Parameter, Signature
from types import SimpleNamespace

from agenticcre.mcp import mammalian_server, optimization_server, prediction_server
from agenticcre.mcp.server_runner import run_server

ERROR = "MODEL_BACKEND_ERROR"
RAISE = "MODEL_BACKEND_RAISE"


def _has(value, marker):
    if isinstance(value, dict):
        return any(_has(item, marker) for item in value.values())
    if isinstance(value, (tuple, list)):
        return any(_has(item, marker) for item in value)
    return isinstance(value, str) and marker in value


def _result(boundary, **kwargs):
    if _has(kwargs, RAISE):
        raise RuntimeError(f"fixture backend exception: {boundary}")
    if _has(kwargs, ERROR):
        return {"error": f"fixture backend failure: {boundary}"}
    payload = {"fixture_boundary": boundary, "received": kwargs, "status": "completed"}
    if boundary in {"decima_predict", "grelu_predict", "mammalian_predict"}:
        payload.update(summary={"mean": 0.25, "max": 0.5, "min": 0.0, "std": 0.1},
                       predictions=[0.25, 0.5])
    elif boundary == "decima_filter_tasks":
        payload.update(target_indices=[1, 3], background_indices=[0, 2],
                       target_count=2, background_count=2)
    elif boundary == "decima_list_celltypes":
        payload.update(celltypes=["myotome", "heart"], count=2)
    elif boundary == "grelu_list_celltypes":
        payload.update(tracks=[{"index": 1, "celltype": "muscle"}],
                       filtered_count=1, total_tracks=3)
    elif boundary == "get_similarity_weights":
        payload.update(weights={"heart": 0.75, "neural": 0.25})
    elif boundary == "mammalian_known_cres":
        payload.update(records=[{"chrom": "chr1", "start": 100, "end": 150}], count=1)
    elif boundary == "mammalian_list_celltypes":
        payload.update(source="census", celltypes=[{"name": "cardiomyocyte", "count": 7}])
    return payload


_PARAMETERS = {
    "decima_predict": ("sequence", "cargo_seq", "fp_name", "insertion_site", "include_utr", "return_full", "target_celltype", "timepoint", "legacy_scaffold"),
    "decima_filter_tasks": ("target_celltype", "timepoint"),
    "decima_list_celltypes": ("timepoint",),
    "grelu_predict": ("sequence", "organism", "model", "celltypes", "aggregate_length", "device"),
    "grelu_list_celltypes": ("organism", "model", "contains", "assay", "max_rows", "device"),
    "get_similarity_weights": ("target_celltype", "timepoint", "similarity_power"),
    "mammalian_predict": ("sequence", "organism", "model", "celltypes", "aggregate_length", "checkpoint", "insertion_site", "anchor_gene", "insert_offset_bp", "device", "checkpoint_filename", "include_reference_delta"),
    "mammalian_known_cres": ("gene_symbol", "species", "sources", "window_kb"),
    "mammalian_list_celltypes": ("organism", "model", "contains", "tissue", "assay", "max_rows", "use_tissue_general", "census_version", "device"),
}


_REQUIRED = {
    "decima_predict": {"sequence"}, "decima_filter_tasks": {"target_celltype"},
    "grelu_predict": {"sequence"}, "get_similarity_weights": {"target_celltype"},
    "mammalian_predict": {"sequence"}, "mammalian_known_cres": {"gene_symbol"},
}


def _backend(name):
    # An explicit stand-in signature rejects unknown or missing SDK keywords.
    required = _REQUIRED.get(name, set())
    signature = Signature(Parameter(
        key, Parameter.KEYWORD_ONLY,
        default=Parameter.empty if key in required else None,
    ) for key in _PARAMETERS[name])

    def invoke(**kwargs):
        signature.bind(**kwargs)
        return _result(name, **kwargs)

    invoke.__signature__ = signature
    return invoke


prediction_server._decima = SimpleNamespace(**{
    name: _backend(name) for name in (
        "decima_predict", "decima_filter_tasks", "decima_list_celltypes"
    )
})
prediction_server._grelu = SimpleNamespace(**{
    name: _backend(name) for name in ("grelu_predict", "grelu_list_celltypes")
})


async def _execute(tool_name, args, direct_handler=None):
    if direct_handler is not None:
        return direct_handler(tool_name, args)
    if _has(args, RAISE):
        raise RuntimeError(f"fixture backend exception: {tool_name}")
    if _has(args, ERROR):
        return {"error": f"fixture backend failure: {tool_name}"}
    if tool_name == "decima_optimize" and "output_csv" in args:
        print("Fixture ISM iteration completed", flush=True)
        return {
            "status": "completed", "best_sequence": "ACGT", "best_score": 1.5,
            "objective_mode": args.get("objective_mode", "log_gap"),
            "received": args, "fixture_boundary": tool_name,
        }
    return {"status": "completed", "fixture_boundary": tool_name, "received": args,
            "best_sequence": "ACGT", "best_score": 1.5,
            "trajectory": [{"iteration": 0, "score": 1.0}, {"iteration": 1, "score": 1.5}]}


prediction_server.execute_with_slurm = _execute
optimization_server.execute_with_slurm = _execute
mammalian_server.execute_with_slurm = _execute
optimization_server._similarity = SimpleNamespace(get_similarity_weights=_backend("get_similarity_weights"))

# Keep ranking/comparison's real CPU implementation. Their invalid candidate
# paths provide operational failures without any model asset.
if sys.argv[1] == "mammalian":
    from agenticcre.sdk.tools import mammalian_tools

    for _name in ("mammalian_predict", "mammalian_known_cres", "mammalian_list_celltypes"):
        setattr(mammalian_tools, _name, _backend(_name))
    mammalian_server._mammalian = mammalian_tools

run_server(sys.argv[1])
