"""
Multi-Initialization Optimization Tools for Claude Agent SDK Integration.

This module provides tools for running ISM optimization from multiple
starting sequences in parallel. This is useful when you have multiple
candidate promoters (e.g., from DE gene TSS regions) and want to find
which one optimizes best for a target cell type.

Key functions:
- multi_init_optimize: Run optimization from multiple starting sequences
- rank_candidates: Rank optimized candidates by score

Usage:
    from agenticcre.sdk.tools.multi_init_tools import multi_init_optimize

    # Optimize from multiple promoter sequences
    result = multi_init_optimize(
        target_celltype="myotome",
        start_sequences=[
            {"gene": "myod1", "sequence": "ATCG..."},
            {"gene": "myog", "sequence": "ATCG..."},
        ],
        timepoint="16hpf",
        max_iterations=100
    )
    print(f"Best candidate: {result['best_candidate']['gene']}")
"""

import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from agenticcre.sdk.tools._opt_cap import clamp_opt_iterations, clamp_opt_inits
from agenticcre.sdk.tools._fs_names import _fs_token
from agenticcre.sdk.tools._ranking_validation import candidate_score, finite_real


def _optimize_single_sequence(
    args: Tuple[Dict[str, str], str, str, int, bool, float, float]
) -> Dict[str, Any]:
    """
    Worker function to optimize a single sequence.

    Args:
        args: Tuple of (sequence_info, target_celltype, timepoint, max_iterations,
              use_similarity_weights, similarity_power, lambda_offtarget)

    Returns:
        Optimization result dict with gene info
    """
    (sequence_info, target_celltype, timepoint, max_iterations,
     use_similarity_weights, similarity_power, lambda_offtarget) = args

    gene = sequence_info.get("gene", "unknown")
    sequence = sequence_info.get("sequence", "")

    if not sequence:
        return {
            "gene": gene,
            "error": "Empty sequence provided",
            "start_sequence": "",
            "optimized_sequence": "",
            "start_score": 0.0,
            "final_score": 0.0,
        }

    try:
        if use_similarity_weights:
            from agenticcre.sdk.tools.similarity_optimize_tools import similarity_optimize
            result = similarity_optimize(
                target_celltype=target_celltype,
                start_sequence=sequence,
                timepoint=timepoint,
                similarity_power=similarity_power,
                lambda_offtarget=lambda_offtarget,
                max_iterations=max_iterations,
                verbose=False,
            )
        else:
            from agenticcre.sdk.tools.decima_tools import decima_optimize
            result = decima_optimize(
                target_celltype=target_celltype,
                start_sequence=sequence,
                timepoint=timepoint,
                max_iterations=max_iterations,
                verbose=False,
            )

        return {
            "gene": gene,
            "start_sequence": sequence,
            "optimized_sequence": result.get("best_sequence", sequence),
            "start_score": result.get("start_score", 0.0),
            "final_score": result.get("best_score", 0.0),
            "improvement": result.get("improvement", 0.0),
            "num_iterations": result.get("num_iterations", 0),
            "converged": result.get("converged", False),
            "target_mean": result.get("target_mean", 0.0),
            "background_mean": result.get("background_mean", 0.0),
        }

    except Exception as e:
        return {
            "gene": gene,
            "error": str(e),
            "start_sequence": sequence,
            "optimized_sequence": sequence,
            "start_score": 0.0,
            "final_score": 0.0,
        }


def multi_init_optimize(
    target_celltype: str,
    start_sequences: List[Dict[str, str]],
    timepoint: str = "16hpf",
    max_iterations: int = 100,
    use_similarity_weights: bool = True,
    similarity_power: float = 2.0,
    lambda_offtarget: float = 1.0,
    parallel: bool = False,  # Default False: GPU/CUDA contexts don't work with multiprocessing
    n_jobs: int = -1,
    verbose: bool = True,
    output_csv: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Run ISM optimization from multiple starting sequences.

    This function runs optimization from each starting sequence (typically
    extracted from DE gene promoters) and returns ranked candidates.

    Args:
        target_celltype: Target cell type to optimize for
        start_sequences: List of dicts with "gene" and "sequence" keys
                        e.g., [{"gene": "myod1", "sequence": "ATCG..."}]
        timepoint: Developmental timepoint (e.g., '16hpf')
        max_iterations: Maximum optimization rounds per sequence
        use_similarity_weights: If True, use similarity-weighted loss (default: True)
        similarity_power: Exponent for similarity weighting (only if use_similarity_weights)
        lambda_offtarget: Weight for off-target penalty
        parallel: If True, run optimizations in parallel (default: False for GPU safety)
        n_jobs: Number of parallel jobs (-1 for all CPUs)
        verbose: Print progress

    Returns:
        Dict with:
            - candidates: List of candidate dicts, sorted by final_score (best first)
                Each candidate has: gene, start_sequence, optimized_sequence,
                start_score, final_score, improvement, rank
            - best_candidate: The highest-scoring candidate
            - summary: Statistics about the optimization run
            - target_celltype: Target cell type
            - timepoint: Timepoint used

    Example:
        >>> # Get promoters from DE genes
        >>> promoters = extract_promoters(de_genes, species="zebrafish")
        >>> start_seqs = [{"gene": p["gene"], "sequence": p["sequence"]}
        ...              for p in promoters["promoters"]]
        >>>
        >>> # Optimize all in parallel
        >>> result = multi_init_optimize(
        ...     target_celltype="myotome",
        ...     start_sequences=start_seqs,
        ...     max_iterations=50
        ... )
        >>> print(f"Best: {result['best_candidate']['gene']}")
    """
    max_iterations = clamp_opt_iterations(max_iterations)
    if not start_sequences:
        return {
            "error": "No starting sequences provided",
            "candidates": [],
            "target_celltype": target_celltype,
            "timepoint": timepoint,
        }

    # Benchmark guardrail: cap the number of seeds (total ISM cost = #seeds x
    # iters). No env set => passthrough. Keep the first N (caller-ordered).
    _kept = clamp_opt_inits(len(start_sequences))
    if _kept < len(start_sequences):
        if verbose:
            print(f"  [AGENTICCRE_MAX_OPT_INITS] capping start_sequences "
                  f"{len(start_sequences)} -> {_kept}")
        start_sequences = start_sequences[:_kept]

    start_time = time.time()

    if verbose:
        print(f"Multi-initialization optimization")
        print(f"  Target: {target_celltype} at {timepoint}")
        print(f"  Starting sequences: {len(start_sequences)}")
        print(f"  Max iterations per sequence: {max_iterations}")
        print(f"  Similarity-weighted loss: {use_similarity_weights}")
        if use_similarity_weights:
            print(f"  Similarity power: {similarity_power}")

    # Prepare arguments for each sequence
    args_list = [
        (seq, target_celltype, timepoint, max_iterations,
         use_similarity_weights, similarity_power, lambda_offtarget)
        for seq in start_sequences
    ]

    # Run optimizations
    results = []

    if parallel and len(start_sequences) > 1:
        # Parallel execution
        if n_jobs == -1:
            n_jobs = min(len(start_sequences), os.cpu_count() or 4)

        if verbose:
            print(f"  Running {len(start_sequences)} optimizations in parallel ({n_jobs} workers)")

        # Note: ProcessPoolExecutor may have issues with GPU models
        # For GPU-based optimization, sequential is safer
        try:
            with ProcessPoolExecutor(max_workers=n_jobs) as executor:
                futures = {
                    executor.submit(_optimize_single_sequence, args): i
                    for i, args in enumerate(args_list)
                }

                for future in as_completed(futures):
                    idx = futures[future]
                    try:
                        result = future.result()
                        results.append(result)
                        if verbose:
                            gene = result.get("gene", "unknown")
                            score = result.get("final_score", 0)
                            print(f"    Completed: {gene} (score={score:.4f})")
                    except Exception as e:
                        gene = start_sequences[idx].get("gene", "unknown")
                        results.append({
                            "gene": gene,
                            "error": str(e),
                            "start_sequence": start_sequences[idx].get("sequence", ""),
                            "optimized_sequence": "",
                            "start_score": 0.0,
                            "final_score": 0.0,
                        })
        except Exception as e:
            # Fall back to sequential if parallel fails
            if verbose:
                print(f"  Parallel execution failed ({e}), falling back to sequential")
            results = []
            parallel = False

    if not parallel or not results:
        # Sequential execution
        if verbose and not results:
            print(f"  Running {len(start_sequences)} optimizations sequentially")

        for i, args in enumerate(args_list):
            if verbose:
                gene = start_sequences[i].get("gene", "unknown")
                print(f"  Optimizing {i+1}/{len(start_sequences)}: {gene}")

            result = _optimize_single_sequence(args)
            results.append(result)

            if verbose:
                score = result.get("final_score", 0)
                print(f"    Done: score={score:.4f}")

    # Sort by final score (best first)
    valid_results = [r for r in results if "error" not in r or r.get("final_score", 0) > 0]
    error_results = [r for r in results if "error" in r and r.get("final_score", 0) == 0]

    valid_results.sort(key=lambda x: x.get("final_score", 0), reverse=True)

    # Add ranks
    for i, result in enumerate(valid_results):
        result["rank"] = i + 1

    for result in error_results:
        result["rank"] = len(valid_results) + 1

    all_results = valid_results + error_results

    # Compute summary statistics
    scores = [r.get("final_score", 0) for r in valid_results]
    improvements = [r.get("improvement", 0) for r in valid_results]

    elapsed_time = time.time() - start_time

    summary = {
        "n_sequences": len(start_sequences),
        "n_successful": len(valid_results),
        "n_failed": len(error_results),
        "best_score": max(scores) if scores else 0,
        "worst_score": min(scores) if scores else 0,
        "mean_score": float(np.mean(scores)) if scores else 0,
        "std_score": float(np.std(scores)) if scores else 0,
        "mean_improvement": float(np.mean(improvements)) if improvements else 0,
        "elapsed_time_seconds": elapsed_time,
    }

    if verbose:
        print(f"\nSummary:")
        print(f"  Successful: {summary['n_successful']}/{summary['n_sequences']}")
        print(f"  Best score: {summary['best_score']:.4f}")
        print(f"  Mean score: {summary['mean_score']:.4f}")
        print(f"  Elapsed time: {elapsed_time:.1f}s")

    # Auto-generate output_csv path if not provided
    if output_csv is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_csv = (
            # Both fields may be a list. A raw f-string put the Python
            # repr -- brackets, quotes, a space -- into the path.
            "optimization_history_multi_init_"
            f"{_fs_token(target_celltype, fallback='target')}_"
            f"{_fs_token(timepoint, fallback='allstages')}_"
            f"{timestamp}.csv"
        )

    # Save summary CSV with all candidates
    try:
        summary_data = []
        for r in all_results:
            summary_data.append({
                "gene": r.get("gene", "unknown"),
                "rank": r.get("rank", 0),
                "start_score": r.get("start_score", 0),
                "final_score": r.get("final_score", 0),
                "improvement": r.get("improvement", 0),
                "num_iterations": r.get("num_iterations", 0),
                "target_mean": r.get("target_mean", 0),
                "background_mean": r.get("background_mean", 0),
                "converged": r.get("converged", False),
                "error": r.get("error", ""),
            })
        pd.DataFrame(summary_data).to_csv(output_csv, index=False)
        if verbose:
            print(f"  Results saved to: {output_csv}")
    except Exception as e:
        if verbose:
            print(f"  Warning: Could not save CSV: {e}")

    return {
        "candidates": all_results,
        "best_candidate": valid_results[0] if valid_results else None,
        "summary": summary,
        "target_celltype": target_celltype,
        "timepoint": timepoint,
        "use_similarity_weights": use_similarity_weights,
        "similarity_power": similarity_power if use_similarity_weights else None,
        "output_csv": output_csv,
    }


def rank_candidates(
    candidates: List[Dict[str, Any]],
    metric: str = "final_score",
    ascending: bool = False,
) -> List[Dict[str, Any]]:
    """
    Rank optimization candidates by a specified metric.

    Args:
        candidates: List of candidate dicts from multi_init_optimize
        metric: Metric to rank by ('final_score', 'improvement', 'target_mean')
        ascending: If True, sort in ascending order

    Returns:
        Sorted list of candidates with updated ranks
    """
    if not isinstance(ascending, bool):
        raise ValueError("ascending must be a boolean")
    if metric not in {"final_score", "improvement", "target_mean"}:
        raise ValueError("metric must be final_score, improvement, or target_mean")
    scored = [(candidate_score(c, metric, i), c) for i, c in enumerate(candidates)]
    ordered = sorted(scored, key=lambda item: item[0], reverse=not ascending)
    return [{**candidate, "rank": i + 1} for i, (_, candidate) in enumerate(ordered)]


def compare_candidates(
    candidates: List[Dict[str, Any]],
    top_k: int = 5,
) -> Dict[str, Any]:
    """
    Compare top candidates from multi-initialization optimization.

    Args:
        candidates: List of candidate dicts
        top_k: Number of top candidates to compare

    Returns:
        Dict with comparison summary
    """
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
        raise ValueError("top_k must be a positive integer")
    if not candidates:
        return {"error": "No candidates to compare"}

    valid = []
    excluded = []
    for i, candidate in enumerate(candidates):
        try:
            score = candidate_score(candidate, "final_score", i)
            for field in ("improvement", "target_mean", "background_mean"):
                if field in candidate:
                    finite_real(candidate[field], f"candidate[{i}].{field}")
        except (ValueError, TypeError) as exc:
            excluded.append({"index": i, "reason": str(exc)})
            continue
        valid.append((score, candidate))

    if not valid:
        return {"error": "No valid completed candidates to compare", "excluded": excluded,
                "n_excluded": len(excluded)}
    valid.sort(key=lambda item: item[0], reverse=True)
    top_candidates = valid[:top_k]
    return {
        "top_candidates": [
            {
                "rank": i + 1,
                "gene": candidate.get("gene", "unknown"),
                "final_score": score,
                "improvement": candidate.get("improvement"),
                "target_mean": candidate.get("target_mean"),
                "background_mean": candidate.get("background_mean"),
            }
            for i, (score, candidate) in enumerate(top_candidates)
        ],
        "n_compared": len(top_candidates),
        "n_excluded": len(excluded),
        "excluded": excluded,
        "best_gene": top_candidates[0][1].get("gene"),
        "best_score": top_candidates[0][0],
        "score_range": {
            "best": top_candidates[0][0],
            "worst": top_candidates[-1][0],
        },
    }


# =============================================================================
# TOOL SCHEMAS FOR ANTHROPIC API
# =============================================================================

MULTI_INIT_TOOL_SCHEMAS = [
    {
        "name": "multi_init_optimize",
        "description": (
            "Run ISM optimization from multiple starting sequences in parallel. "
            "Useful for optimizing sequences extracted from multiple DE gene promoters "
            "to find which one achieves best specificity for the target cell type. "
            "Returns ranked candidates with optimization results."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "target_celltype": {
                    "type": "string",
                    "description": "Target cell type to optimize for (e.g., 'myotome')"
                },
                "start_sequences": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "gene": {"type": "string"},
                            "sequence": {"type": "string"}
                        },
                        "required": ["gene", "sequence"]
                    },
                    "description": "List of starting sequences with gene names"
                },
                "timepoint": {
                    "type": "string",
                    "description": "Developmental timepoint",
                    "default": "16hpf"
                },
                "max_iterations": {
                    "type": "integer",
                    "description": "Max optimization rounds per sequence",
                    "default": 100
                },
                "use_similarity_weights": {
                    "type": "boolean",
                    "description": "Use similarity-weighted loss function",
                    "default": True
                },
                "similarity_power": {
                    "type": "number",
                    "description": "Exponent for similarity weighting",
                    "default": 2.0
                },
                "parallel": {
                    "type": "boolean",
                    "description": "Run optimizations in parallel (default False for GPU safety)",
                    "default": False
                },
                "output_csv": {
                    "type": "string",
                    "description": "Path to save results CSV with per-candidate scores. If not provided, auto-generates filename."
                }
            },
            "required": ["target_celltype", "start_sequences"]
        }
    },
    {
        "name": "compare_candidates",
        "description": (
            "Compare top candidates from multi-initialization optimization. "
            "Shows a summary comparison of the best-performing sequences."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "candidates": {
                    "type": "array",
                    "description": "List of candidate dicts from multi_init_optimize"
                },
                "top_k": {
                    "type": "integer",
                    "description": "Number of top candidates to compare",
                    "default": 5
                }
            },
            "required": ["candidates"]
        }
    }
]


# =============================================================================
# TOOL DISPATCHER
# =============================================================================

MULTI_INIT_TOOL_FUNCTIONS = {
    "multi_init_optimize": multi_init_optimize,
    "compare_candidates": compare_candidates,
    "rank_candidates": rank_candidates,
}


def handle_multi_init_tool_call(
    tool_name: str,
    tool_input: Dict[str, Any]
) -> Dict[str, Any]:
    """Dispatch a multi-init optimization tool call."""
    if tool_name not in MULTI_INIT_TOOL_FUNCTIONS:
        raise ValueError(
            f"Unknown tool: {tool_name}. "
            f"Available: {list(MULTI_INIT_TOOL_FUNCTIONS.keys())}"
        )

    try:
        return MULTI_INIT_TOOL_FUNCTIONS[tool_name](**tool_input)
    except Exception as e:
        return {
            "error": str(e),
            "tool_name": tool_name,
            "tool_input": tool_input,
        }
