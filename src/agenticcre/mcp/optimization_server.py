"""
MCP server for optimization tools.

Wraps sequence optimization functions as MCP tools. All optimization tools
route through the SLURM-aware execution wrapper for GPU resource management.

Tools (12):
- decima_optimize: Directed evolution optimization (zebrafish)
- decima_optimize_seeds: Submit N parallel seeds; returns csv_paths immediately
- decima_optimize_seeds_wait: Wait for submitted seeds; returns final scores
- similarity_optimize: Similarity-weighted optimization
- get_similarity_weights: Preview similarity weights for a target
- multi_init_optimize: Parallel optimization from multiple starts
- compare_candidates: Compare top optimization candidates
- rank_candidates: Rank candidates by specificity
- coda_optimize: Gradient-based optimization (human MPRA)
- ledidi_edit: Gradient-based sequence editing
- ledidi_optimize: Gradient-based de novo optimization
- ledidi_compare_to_ism: Compare Ledidi vs ISM approaches
"""

import asyncio
import json
import os
import uuid
from datetime import datetime
from typing import Any, Dict, List

# Store for in-flight seed tasks: run_id -> List[asyncio.Task]
# Persists for the lifetime of the MCP server process so that
# decima_optimize_seeds_wait can retrieve tasks started by
# decima_optimize_seeds in a prior tool call.
_pending_seed_tasks: Dict[str, List[asyncio.Task]] = {}
_pending_seed_meta: Dict[str, Dict[str, Any]] = {}  # run_id -> metadata

from claude_agent_sdk import tool, create_sdk_mcp_server

from agenticcre.mcp.schema_utils import enrich_description
from agenticcre.mcp.slurm_wrapper import execute_with_slurm, execute_direct


# Lazy imports for CPU-only tools that run in-process
_similarity = None
_multi_init = None


def _get_similarity():
    global _similarity
    if _similarity is None:
        from agenticcre.sdk.tools import similarity_optimize_tools as _similarity
    return _similarity


def _get_multi_init():
    global _multi_init
    if _multi_init is None:
        from agenticcre.sdk.tools import multi_init_tools as _multi_init
    return _multi_init


# ---------------------------------------------------------------------------
# Decima optimization
# ---------------------------------------------------------------------------

@tool(
    "decima_optimize",
    enrich_description(
        "Optimize a DNA sequence for target cell type specificity using directed "
        "evolution. Iteratively mutates the sequence to maximize activity in target "
        "cells while minimizing activity in background cells. If no start_sequence "
        "is provided, generates a random sequence (default: 200bp). Supports "
        "temporal pattern optimization across multiple timepoints",
        "decima_optimize",
        when_to_use="Use for de novo design or improving existing sequences",
        prerequisites="Run decima_filter_tasks first to verify cell type exists",
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {
                "type": "string",
                "description": "Target cell type to optimize for (e.g., 'myotome')",
            },
            "start_sequence": {
                "type": "string",
                "description": "Starting DNA sequence. If not provided, generates random sequence.",
            },
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint (used when temporal_pattern is not set)",
                "default": "16hpf",
            },
            "element_length": {
                "type": "integer",
                "description": "Length of random sequence if no start_sequence (default: 200)",
                "default": 200,
            },
            "max_iterations": {
                "type": "integer",
                "description": "Maximum optimization rounds (default: 100)",
                "default": 100,
            },
            "cargo_seq": {
                "type": "string",
                "description": "Cargo sequence appended after element. Defaults to EBFP (717bp) to match training constructs. Pass empty string for no cargo.",
            },
            "output_csv": {
                "type": "string",
                "description": "Path to save optimization history CSV.",
            },
            "temporal_pattern": {
                "type": "string",
                "enum": ["increasing", "decreasing", "pulse", "sustained"],
                "description": "Optional temporal pattern to optimize for across timepoints.",
            },
            "timepoints": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Timepoints for temporal optimization (e.g., ['16hpf', '24hpf']).",
            },
            "lambda_pattern": {
                "type": "number",
                "description": "Weight for temporal pattern penalty (default: 0.3)",
                "default": 0.3,
            },
            "peak_timepoint": {
                "type": "string",
                "description": "For 'pulse' pattern, the timepoint at which expression should peak.",
            },
            "objective_mode": {
                "type": "string",
                "enum": [
                    "simple", "log_gap", "similarity_weighted", "min_gap",
                    "hybrid_weighted_ratio", "two_phase",
                ],
                "description": (
                    "Objective function for optimization. Default: log_gap "
                    "(best for specificity/imaging). Use 'simple' for maximum "
                    "raw expression gap."
                ),
                "default": "log_gap",
            },
        },
        "required": ["target_celltype"],
    },
)
async def decima_optimize_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    result = await execute_with_slurm("decima_optimize", args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "decima_optimize_seeds",
    enrich_description(
        "Run ISM optimization from N independent random seeds in parallel. "
        "Submits N separate SLURM GPU jobs simultaneously, each optimizing the "
        "same target cell type from a different starting sequence. Returns all "
        "seed results plus the best-performing seed. CSV paths are deterministic "
        "and returned in csv_paths for live ISM viewer integration",
        "decima_optimize_seeds",
        when_to_use=(
            "Use to escape local optima — parallel seeds explore the sequence "
            "space simultaneously, then pick the best result. Recommended over "
            "single-seed optimization for important designs"
        ),
        prerequisites="Run decima_filter_tasks first to verify cell type exists",
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {
                "type": "string",
                "description": "Target cell type to optimize for (e.g., 'myotome')",
            },
            "n_seeds": {
                "type": "integer",
                "description": "Number of parallel seeds to run (default: 3)",
                "default": 3,
            },
            "seeds": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "start_sequence": {"type": "string"},
                        "output_csv": {"type": "string"},
                    },
                },
                "description": (
                    "Optional per-seed overrides. If not provided, generates "
                    "n_seeds random starts. Each item may specify start_sequence "
                    "and/or output_csv."
                ),
            },
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint",
                "default": "16hpf",
            },
            "element_length": {
                "type": "integer",
                "description": "Length of random sequence if no start_sequence (default: 200)",
                "default": 200,
            },
            "max_iterations": {
                "type": "integer",
                "description": "Maximum optimization rounds per seed (default: 100)",
                "default": 100,
            },
            "output_dir": {
                "type": "string",
                "description": "Directory for CSV outputs. Defaults to AGENTICCRE_SLURM_OUTPUT_DIR or '.'",
            },
        },
        "required": ["target_celltype"],
    },
)
async def decima_optimize_seeds_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    """Submit N parallel seeds and return csv_paths IMMEDIATELY.

    SLURM jobs are fired off as background asyncio tasks — this call does
    NOT block waiting for them to finish.  The StreamingUI picks up
    csv_paths from this result and starts the ISM viewer immediately, so
    the user watches all seeds evolve in real time while the jobs run.

    Call decima_optimize_seeds_wait(run_id) to collect final scores once
    you are ready for the results (or when the agent needs them).
    """
    target_celltype = args["target_celltype"]
    timepoint = args.get("timepoint", "16hpf")
    max_iterations = args.get("max_iterations", 100)
    element_length = args.get("element_length", 200)
    n_seeds = args.get("n_seeds", 3)
    seed_overrides: List[Dict[str, Any]] = args.get("seeds", [])

    output_dir = args.get("output_dir") or os.environ.get("AGENTICCRE_SLURM_OUTPUT_DIR", ".")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_id = f"{target_celltype}_{timestamp}_{uuid.uuid4().hex[:8]}"

    # Build per-seed args with deterministic CSV paths
    seed_args_list: List[Dict[str, Any]] = []
    csv_paths: List[str] = []
    for i in range(n_seeds):
        override = seed_overrides[i] if i < len(seed_overrides) else {}
        csv_path = override.get(
            "output_csv",
            os.path.join(output_dir, f"seed_{i}_{target_celltype}_{timestamp}_optimization.csv"),
        )
        csv_paths.append(csv_path)
        seed_arg: Dict[str, Any] = {
            "target_celltype": target_celltype,
            "timepoint": timepoint,
            "max_iterations": max_iterations,
            "element_length": element_length,
            "output_csv": csv_path,
        }
        if "start_sequence" in override:
            seed_arg["start_sequence"] = override["start_sequence"]
        seed_args_list.append(seed_arg)

    # Fire off all SLURM jobs as background asyncio tasks (non-blocking)
    tasks = [
        asyncio.create_task(execute_with_slurm("decima_optimize", seed_arg))
        for seed_arg in seed_args_list
    ]
    _pending_seed_tasks[run_id] = tasks
    _pending_seed_meta[run_id] = {
        "n_seeds": n_seeds,
        "target_celltype": target_celltype,
        "csv_paths": csv_paths,
        "timepoint": timepoint,
    }

    # Return csv_paths immediately — jobs are still running in background
    return {"content": [{"type": "text", "text": json.dumps({
        "run_id": run_id,
        "status": "submitted",
        "n_seeds": n_seeds,
        "target_celltype": target_celltype,
        "csv_paths": csv_paths,
        "message": (
            f"Submitted {n_seeds} parallel seeds. "
            f"ISM viewer is now watching the CSV files. "
            f"Call decima_optimize_seeds_wait with run_id={run_id!r} to collect final results."
        ),
    }, indent=2, default=str)}]}


@tool(
    "decima_optimize_seeds_wait",
    enrich_description(
        "Wait for parallel seeds submitted by decima_optimize_seeds to finish "
        "and return their final scores. Blocks until all SLURM jobs complete. "
        "Returns per-seed results and the best-performing seed",
        "decima_optimize_seeds_wait",
        when_to_use=(
            "Call this after decima_optimize_seeds once you are ready to use "
            "the final results. The ISM viewer will have been running live "
            "during the wait — use the best_seed result to proceed."
        ),
    ),
    {
        "type": "object",
        "properties": {
            "run_id": {
                "type": "string",
                "description": "run_id returned by decima_optimize_seeds",
            },
        },
        "required": ["run_id"],
    },
)
async def decima_optimize_seeds_wait_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    run_id = args["run_id"]
    tasks = _pending_seed_tasks.get(run_id)
    meta = _pending_seed_meta.get(run_id, {})

    if tasks is None:
        return {"content": [{"type": "text", "text": json.dumps({
            "error": f"Unknown run_id {run_id!r}. Was decima_optimize_seeds called first?",
        })}]}

    csv_paths: List[str] = meta.get("csv_paths", [])
    n_seeds: int = meta.get("n_seeds", len(tasks))

    # Wait for all background tasks
    raw_results = await asyncio.gather(*tasks, return_exceptions=True)

    # Clean up
    del _pending_seed_tasks[run_id]
    del _pending_seed_meta[run_id]

    # Collect per-seed results
    seed_results = []
    for i, (raw, csv_path) in enumerate(zip(raw_results, csv_paths)):
        if isinstance(raw, Exception):
            seed_results.append({"seed": i, "output_csv": csv_path, "error": str(raw)})
        else:
            entry: Dict[str, Any] = {"seed": i, "output_csv": csv_path}
            if isinstance(raw, dict):
                entry.update({k: v for k, v in raw.items() if k != "output_csv"})
            seed_results.append(entry)

    successful = [r for r in seed_results if "error" not in r]
    best_seed = (
        max(successful, key=lambda r: r.get("final_score", 0))
        if successful
        else None
    )

    return {"content": [{"type": "text", "text": json.dumps({
        "run_id": run_id,
        "n_seeds": n_seeds,
        "target_celltype": meta.get("target_celltype"),
        "csv_paths": csv_paths,
        "seeds": seed_results,
        "best_seed": best_seed,
    }, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Multi-seed parallel optimization
# ---------------------------------------------------------------------------

@tool(
    "decima_optimize_seeds",
    enrich_description(
        "Run ISM optimization from multiple random seeds in parallel by submitting "
        "one SLURM GPU job per seed simultaneously. All seeds share the same target "
        "cell type, timepoint, and objective. Results are ranked by final specificity "
        "score so the best sequence is immediately identifiable",
        "decima_optimize_seeds",
        when_to_use=(
            "Use when you want to compare multiple seeds or need robustness evidence. "
            "Seeds run in parallel (not sequentially) — wall time equals the slowest seed"
        ),
        prerequisites="Run decima_filter_tasks first to verify cell type exists",
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {
                "type": "string",
                "description": "Target cell type (e.g., 'midbrain-hindbrain boundary')",
            },
            "seeds": {
                "type": "array",
                "description": (
                    "List of seed configurations. Each seed can override max_iterations "
                    "and optionally provide a start_sequence (omit for random seed)."
                ),
                "items": {
                    "type": "object",
                    "properties": {
                        "max_iterations": {
                            "type": "integer",
                            "description": "Optimization rounds for this seed (default: 100)",
                            "default": 100,
                        },
                        "start_sequence": {
                            "type": "string",
                            "description": "Starting sequence for this seed. Omit for random.",
                        },
                        "output_csv": {
                            "type": "string",
                            "description": "Path to save this seed's optimization history CSV.",
                        },
                    },
                },
                "minItems": 1,
            },
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint",
                "default": "16hpf",
            },
            "element_length": {
                "type": "integer",
                "description": "Sequence length for random seeds (default: 200)",
                "default": 200,
            },
            "objective_mode": {
                "type": "string",
                "enum": [
                    "simple", "log_gap", "similarity_weighted", "min_gap",
                    "hybrid_weighted_ratio", "two_phase",
                ],
                "description": "Objective function shared across all seeds (default: log_gap)",
                "default": "log_gap",
            },
            "cargo_seq": {
                "type": "string",
                "description": "Cargo sequence appended after element. Defaults to EBFP.",
            },
        },
        "required": ["target_celltype", "seeds"],
    },
)
async def decima_optimize_seeds_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    """Submit N decima_optimize SLURM jobs in parallel and wait for all to finish."""
    target_celltype = args["target_celltype"]
    seeds = args["seeds"]

    # Build shared base arguments
    base_args: Dict[str, Any] = {
        "target_celltype": target_celltype,
        "timepoint": args.get("timepoint", "16hpf"),
        "objective_mode": args.get("objective_mode", "log_gap"),
        "element_length": args.get("element_length", 200),
    }
    if "cargo_seq" in args:
        base_args["cargo_seq"] = args["cargo_seq"]

    # Build per-seed coroutines
    seed_coroutines = []
    for seed in seeds:
        seed_args = dict(base_args)
        seed_args["max_iterations"] = seed.get("max_iterations", 100)
        if "start_sequence" in seed:
            seed_args["start_sequence"] = seed["start_sequence"]
        if "output_csv" in seed:
            seed_args["output_csv"] = seed["output_csv"]
        seed_coroutines.append(execute_with_slurm("decima_optimize", seed_args))

    # Submit all seeds in parallel, wait for all
    raw_results = await asyncio.gather(*seed_coroutines, return_exceptions=True)

    # Process and rank results
    seed_results = []
    for i, result in enumerate(raw_results):
        seed_cfg = seeds[i]
        if isinstance(result, Exception):
            seed_results.append({
                "seed_index": i,
                "max_iterations": seed_cfg.get("max_iterations", 100),
                "status": "failed",
                "error": str(result),
            })
        elif isinstance(result, dict) and "error" in result:
            seed_results.append({
                "seed_index": i,
                "max_iterations": seed_cfg.get("max_iterations", 100),
                "status": "failed",
                "error": result["error"],
                "slurm_job_id": result.get("_slurm_job_id"),
            })
        else:
            seed_results.append({
                "seed_index": i,
                "max_iterations": seed_cfg.get("max_iterations", 100),
                "status": "completed",
                "best_sequence": result.get("best_sequence"),
                "final_score": result.get("final_score"),
                "initial_score": result.get("initial_score"),
                "improvement": result.get("improvement"),
                "iterations_completed": result.get("iterations_completed"),
                "slurm_job_id": result.get("_slurm_job_id"),
                "elapsed_seconds": result.get("_slurm_elapsed_seconds"),
            })

    # Rank completed seeds by final_score descending
    completed = [r for r in seed_results if r["status"] == "completed"
                 and r.get("final_score") is not None]
    completed.sort(key=lambda r: r["final_score"], reverse=True)

    summary = {
        "total_seeds": len(seeds),
        "completed": len(completed),
        "failed": sum(1 for r in seed_results if r["status"] == "failed"),
        "best_sequence": completed[0]["best_sequence"] if completed else None,
        "best_score": completed[0]["final_score"] if completed else None,
        "seed_index_of_best": completed[0]["seed_index"] if completed else None,
        "results_ranked_by_score": completed,
        "all_results": seed_results,
    }

    return {"content": [{"type": "text", "text": json.dumps(summary, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Similarity-weighted optimization
# ---------------------------------------------------------------------------

@tool(
    "similarity_optimize",
    enrich_description(
        "Optimize a DNA sequence for cell-type specificity using ISM with "
        "similarity-weighted loss. Weights off-target penalties by cell-type "
        "dissimilarity. Use similarity_power to control weighting strength",
        "similarity_optimize",
        when_to_use="Use when you want to preserve features of an existing sequence",
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {
                "type": "string",
                "description": "Target cell type to optimize for",
            },
            "start_sequence": {
                "type": "string",
                "description": "Starting DNA sequence to optimize.",
            },
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint",
                "default": "16hpf",
            },
            "similarity_power": {
                "type": "number",
                "description": "Power for similarity weighting (default: 2.0)",
                "default": 2.0,
            },
            "lambda_offtarget": {
                "type": "number",
                "description": "Off-target penalty weight (default: 1.0)",
                "default": 1.0,
            },
            "max_iterations": {
                "type": "integer",
                "description": "Maximum optimization rounds (default: 100)",
                "default": 100,
            },
            "element_length": {
                "type": "integer",
                "description": "Sequence length if generating random start (default: 200)",
                "default": 200,
            },
            "output_csv": {
                "type": "string",
                "description": "Path to save optimization history CSV.",
            },
        },
        "required": ["target_celltype"],
    },
)
async def similarity_optimize_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    result = await execute_with_slurm("similarity_optimize", args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "get_similarity_weights",
    enrich_description(
        "Get similarity-based penalty weights for off-target cell types. "
        "Shows how each cell type would be weighted in the similarity-weighted loss",
        "get_similarity_weights",
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {
                "type": "string",
                "description": "Target cell type",
            },
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint",
                "default": "16hpf",
            },
            "similarity_power": {
                "type": "number",
                "description": "Power for similarity weighting (default: 2.0)",
                "default": 2.0,
            },
        },
        "required": ["target_celltype"],
    },
)
async def get_similarity_weights_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_similarity()
    result = await execute_direct(mod.get_similarity_weights, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Multi-initialization optimization
# ---------------------------------------------------------------------------

@tool(
    "multi_init_optimize",
    enrich_description(
        "Run ISM optimization from multiple starting sequences in parallel. "
        "Useful for optimizing sequences from multiple DE gene promoters. "
        "Returns ranked candidates with optimization results",
        "multi_init_optimize",
        when_to_use="Use when you have multiple candidate starting sequences",
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {
                "type": "string",
                "description": "Target cell type to optimize for",
            },
            "start_sequences": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "gene": {"type": "string"},
                        "sequence": {"type": "string"},
                    },
                    "required": ["gene", "sequence"],
                },
                "description": "List of {gene, sequence} starting points",
            },
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint",
                "default": "16hpf",
            },
            "max_iterations": {
                "type": "integer",
                "description": "Maximum optimization rounds (default: 100)",
                "default": 100,
            },
            "use_similarity_weights": {
                "type": "boolean",
                "description": "Use similarity-weighted loss (default: True)",
                "default": True,
            },
            "similarity_power": {
                "type": "number",
                "description": "Power for similarity weighting (default: 2.0)",
                "default": 2.0,
            },
            "parallel": {
                "type": "boolean",
                "description": "Run optimizations in parallel (default: False)",
                "default": False,
            },
            "output_csv": {
                "type": "string",
                "description": "Path to save optimization history CSV.",
            },
        },
        "required": ["target_celltype", "start_sequences"],
    },
)
async def multi_init_optimize_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    result = await execute_with_slurm("multi_init_optimize", args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "compare_candidates",
    enrich_description(
        "Compare top candidates from multi-initialization optimization. "
        "Shows a summary comparison of the best-performing sequences",
        "compare_candidates",
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "candidates": {
                "type": "array",
                "description": "List of candidate dicts from multi_init_optimize",
            },
            "top_k": {
                "type": "integer",
                "description": "Number of top candidates to compare (default: 5)",
                "default": 5,
            },
        },
        "required": ["candidates"],
    },
)
async def compare_candidates_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_multi_init()
    result = await execute_direct(mod.compare_candidates, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "rank_candidates",
    enrich_description(
        "Rank optimization candidates by specificity score",
        "rank_candidates",
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "candidates": {
                "type": "array",
                "description": "List of candidate dicts from multi_init_optimize",
            },
        },
        "required": ["candidates"],
    },
)
async def rank_candidates_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_multi_init()
    result = await execute_direct(mod.rank_candidates, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# CODA optimization (human)
# ---------------------------------------------------------------------------

@tool(
    "coda_optimize",
    enrich_description(
        "Optimize a DNA sequence for target cell type specificity using "
        "gradient-based optimization (FastSeqProp + MinGapEnergy). "
        "Maximizes activity in target human cell type while minimizing off-targets",
        "coda_optimize",
        when_to_use="Use for human MPRA sequence design (K562/HepG2/SKNSH)",
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {
                "type": "string",
                "enum": ["K562", "HepG2", "SKNSH"],
                "description": "Target cell type (K562=blood, HepG2=liver, SKNSH=neural)",
            },
            "start_sequence": {
                "type": "string",
                "description": "Starting DNA sequence. If not provided, generates random.",
            },
            "element_length": {
                "type": "integer",
                "description": "Sequence length (default: 200)",
                "default": 200,
            },
            "n_steps": {
                "type": "integer",
                "description": "Optimization steps (default: 100)",
                "default": 100,
            },
            "learning_rate": {
                "type": "number",
                "description": "Learning rate (default: 0.1)",
                "default": 0.1,
            },
            "lambda_specificity": {
                "type": "number",
                "description": "Specificity penalty weight (default: 1.0)",
                "default": 1.0,
            },
            "output_csv": {
                "type": "string",
                "description": "Path to save optimization history CSV.",
            },
        },
        "required": ["target_celltype"],
    },
)
async def coda_optimize_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    result = await execute_with_slurm("coda_optimize", args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Ledidi tools (gradient-based editing)
# ---------------------------------------------------------------------------

@tool(
    "ledidi_edit",
    enrich_description(
        "Edit a DNA sequence using gradient-based optimization (Ledidi). "
        "Uses Gumbel-Softmax to find minimal edits needed for cell-type specificity. "
        "Faster than ISM for targeted refinement of existing sequences",
        "ledidi_edit",
        when_to_use="Use to REFINE an existing sequence with targeted edits",
        prerequisites="Have an existing sequence to edit",
    ),
    {
        "type": "object",
        "properties": {
            "sequence": {
                "type": "string",
                "description": "DNA sequence to edit",
            },
            "target_celltype": {
                "type": "string",
                "description": "Target cell type for specificity",
            },
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint",
                "default": "16hpf",
            },
            "max_edits": {
                "type": "integer",
                "description": "Maximum number of edits allowed",
            },
            "max_iter": {
                "type": "integer",
                "description": "Maximum iterations (default: 500)",
                "default": 500,
            },
            "learning_rate": {
                "type": "number",
                "description": "Learning rate (default: 100.0)",
                "default": 100.0,
            },
            "tau": {
                "type": "number",
                "description": "Gumbel-Softmax temperature (default: 1.0)",
                "default": 1.0,
            },
            "l": {
                "type": "number",
                "description": "Sparsity regularization (default: 0.1)",
                "default": 0.1,
            },
            "batch_size": {
                "type": "integer",
                "description": "Batch size for gradient estimation (default: 16)",
                "default": 16,
            },
            "output_csv": {
                "type": "string",
                "description": "Path to save editing history CSV.",
            },
        },
        "required": ["sequence", "target_celltype"],
    },
)
async def ledidi_edit_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    result = await execute_with_slurm("ledidi_edit", args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "ledidi_optimize",
    enrich_description(
        "Optimize a DNA sequence for cell-type specificity using Ledidi gradient "
        "descent. Faster than ISM for many edits. Can generate random starting "
        "sequences and run multiple restarts",
        "ledidi_optimize",
        when_to_use="Use for de novo design when speed matters more than ISM precision",
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {
                "type": "string",
                "description": "Target cell type for specificity",
            },
            "start_sequence": {
                "type": "string",
                "description": "Starting DNA sequence. If not provided, generates random.",
            },
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint",
                "default": "16hpf",
            },
            "element_length": {
                "type": "integer",
                "description": "Sequence length if generating random start (default: 200)",
                "default": 200,
            },
            "max_iter": {
                "type": "integer",
                "description": "Maximum iterations (default: 500)",
                "default": 500,
            },
            "l": {
                "type": "number",
                "description": "Sparsity regularization (default: 0.1)",
                "default": 0.1,
            },
            "n_restarts": {
                "type": "integer",
                "description": "Number of random restarts (default: 1)",
                "default": 1,
            },
            "output_csv": {
                "type": "string",
                "description": "Path to save optimization history CSV.",
            },
        },
        "required": ["target_celltype"],
    },
)
async def ledidi_optimize_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    result = await execute_with_slurm("ledidi_optimize", args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "ledidi_compare_to_ism",
    enrich_description(
        "Compare Ledidi gradient-based editing to ISM greedy optimization. "
        "Runs both methods on the same starting sequence and compares results",
        "ledidi_compare_to_ism",
        risk_tier="HIGH",
        when_to_use="Use to benchmark Ledidi vs ISM for a specific target",
    ),
    {
        "type": "object",
        "properties": {
            "sequence": {
                "type": "string",
                "description": "DNA sequence to test both methods on",
            },
            "target_celltype": {
                "type": "string",
                "description": "Target cell type",
            },
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint",
                "default": "16hpf",
            },
            "max_iter_ledidi": {
                "type": "integer",
                "description": "Max iterations for Ledidi (default: 200)",
                "default": 200,
            },
            "max_iterations_ism": {
                "type": "integer",
                "description": "Max iterations for ISM (default: 50)",
                "default": 50,
            },
        },
        "required": ["sequence", "target_celltype"],
    },
)
async def ledidi_compare_to_ism_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    result = await execute_with_slurm("ledidi_compare_to_ism", args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Server factory
# ---------------------------------------------------------------------------

def create_optimization_server():
    """Create the optimization MCP server with all 11 optimization tools."""
    return create_sdk_mcp_server(
        "optimization",
        version="1.0.0",
        tools=[
            decima_optimize_mcp,
            decima_optimize_seeds_mcp,
            similarity_optimize_mcp,
            get_similarity_weights_mcp,
            multi_init_optimize_mcp,
            compare_candidates_mcp,
            rank_candidates_mcp,
            coda_optimize_mcp,
            ledidi_edit_mcp,
            ledidi_optimize_mcp,
            ledidi_compare_to_ism_mcp,
        ],
    )
