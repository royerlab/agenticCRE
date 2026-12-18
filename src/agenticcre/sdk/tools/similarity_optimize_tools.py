"""
Similarity-Weighted Optimization Tools for Claude Agent SDK Integration.

This module provides ISM optimization with similarity-weighted loss functions.
The key innovation is weighting off-target penalties by cell-type dissimilarity,
so that activation in biologically dissimilar cell types is penalized more heavily.

Key functions:
- similarity_optimize: ISM optimization with similarity-weighted loss
- get_similarity_weights: Get precomputed similarity weights for a target

Usage:
    from agenticcre.sdk.tools.similarity_optimize_tools import similarity_optimize

    result = similarity_optimize(
        target_celltype="myotome",
        start_sequence="ATCGATCG...",
        timepoint="16hpf",
        similarity_power=2.0,
        max_iterations=100
    )
    print(f"Final score: {result['best_score']:.4f}")
"""

import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from agenticcre.data import paths
from agenticcre.design.similarity_weighted_loss import SIMILARITY_MATRIX_HINT
from agenticcre.sdk.tools._opt_cap import clamp_opt_iterations
from agenticcre.sdk.tools._fs_names import _fs_token


def _load_similarity_data(project_root: Optional[Path] = None):
    """
    Load precomputed similarity matrix and task-to-celltype mapping.

    Returns:
        Tuple of (similarity_matrix, task_to_celltype)
    """
    if project_root is None:
        similarity_path = paths.repo_path(
            "data", "similarities", "celltype_similarity_cosine.csv"
        )
        mapping_path = paths.repo_path("data", "task_to_celltype_mapping.json")
    else:
        project_root = Path(project_root)
        similarity_path = (
            project_root / "data" / "similarities" / "celltype_similarity_cosine.csv"
        )
        mapping_path = project_root / "data" / "task_to_celltype_mapping.json"

    # Load similarity matrix
    if not similarity_path.exists():
        raise FileNotFoundError(
            f"Similarity matrix not found at {similarity_path}. " + SIMILARITY_MATRIX_HINT
        )
    similarity_matrix = pd.read_csv(similarity_path, index_col=0)

    # Load task-to-celltype mapping
    import json
    if not mapping_path.exists():
        raise FileNotFoundError(
            f"Task mapping not found at {mapping_path}. "
            "Reinstall agenticcre so setup.py copies it into agenticcre/_resources, "
            "or run from a source checkout that keeps it under data/."
        )
    with open(mapping_path) as f:
        task_to_celltype = {int(k): v for k, v in json.load(f).items()}

    return similarity_matrix, task_to_celltype


def get_similarity_weights(
    target_celltype: str,
    timepoint: str = "16hpf",
    similarity_power: float = 2.0,
) -> Dict[str, Any]:
    """
    Get similarity-based weights for off-target cell types.

    This shows how off-target cell types would be weighted in the loss function.
    Higher weights mean the cell type is more dissimilar to the target and will
    be penalized more heavily.

    Args:
        target_celltype: Target cell type name
        timepoint: Developmental timepoint
        similarity_power: Exponent for dissimilarity weighting (default: 2.0)

    Returns:
        Dict with:
            - target_celltype: The target cell type
            - weights: Dict mapping celltype -> weight
            - top_penalized: Cell types with highest penalty weights
            - least_penalized: Cell types with lowest penalty weights
            - weight_stats: Statistics about weight distribution
    """
    from agenticcre.sdk.tools.decima_tools import get_tools_instance

    tools = get_tools_instance()
    target_tasks, background_tasks = tools.filter_celltypes(target_celltype, timepoint)

    if len(target_tasks) == 0:
        return {
            "error": f"No tasks found for {target_celltype} at {timepoint}",
            "target_celltype": target_celltype,
            "timepoint": timepoint,
        }

    # Load similarity data
    try:
        similarity_matrix, task_to_celltype = _load_similarity_data()
    except FileNotFoundError as e:
        return {
            "error": str(e),
            "target_celltype": target_celltype,
        }

    # Get target cell type name from tasks
    target_celltypes = target_tasks['zebrafish_anatomy_ontology_class_fine'].unique().tolist()
    target_ct = target_celltypes[0] if target_celltypes else target_celltype

    # Compute weights for each background cell type
    weights = {}
    for idx in background_tasks.index:
        if idx not in task_to_celltype:
            continue

        bg_celltype = task_to_celltype[idx]["celltype"]

        # Look up similarity
        if target_ct in similarity_matrix.index and bg_celltype in similarity_matrix.columns:
            sim = similarity_matrix.loc[target_ct, bg_celltype]
        else:
            sim = 0.5  # Default

        # Normalize to [0, 1] and compute weight
        sim_normalized = (sim + 1.0) / 2.0
        weight = (1.0 - sim_normalized) ** similarity_power
        weights[bg_celltype] = weight

    # Sort by weight
    sorted_weights = sorted(weights.items(), key=lambda x: x[1], reverse=True)

    weight_values = list(weights.values())

    return {
        "target_celltype": target_ct,
        "timepoint": timepoint,
        "similarity_power": similarity_power,
        "weights": weights,
        "top_penalized": sorted_weights[:10],
        "least_penalized": sorted_weights[-10:],
        "weight_stats": {
            "mean": float(np.mean(weight_values)) if weight_values else 0,
            "std": float(np.std(weight_values)) if weight_values else 0,
            "min": float(np.min(weight_values)) if weight_values else 0,
            "max": float(np.max(weight_values)) if weight_values else 0,
        },
        "n_offtargets": len(weights),
    }


def similarity_optimize(
    target_celltype: str,
    start_sequence: Optional[str] = None,
    timepoint: str = "16hpf",
    similarity_power: float = 2.0,
    lambda_offtarget: float = 1.0,
    max_iterations: int = 100,
    element_length: int = 200,
    cargo_seq: str = "",
    early_stopping_patience: int = 10,
    min_improvement: float = 0.001,
    verbose: bool = True,
    output_csv: Optional[str] = None,
) -> Dict[str, Any]:
    """
    ISM optimization with similarity-weighted loss function.

    This extends the basic ISM optimization by weighting off-target penalties
    based on cell-type similarity. Dissimilar cell types (e.g., neurons when
    targeting muscle) receive higher penalty weights than similar cell types
    (e.g., somites when targeting muscle).

    Loss = target_mean - lambda * weighted_offtarget_mean
    where weight[i] = (1 - similarity[target, i]) ^ power

    Args:
        target_celltype: Target cell type to optimize for
        start_sequence: Starting DNA sequence. If None, generates random sequence.
        timepoint: Developmental timepoint (e.g., '16hpf')
        similarity_power: Exponent for dissimilarity weighting (default: 2.0)
                         Higher values amplify differences between similar/dissimilar
        lambda_offtarget: Weight for off-target penalty term (default: 1.0)
        max_iterations: Maximum optimization rounds (default: 100)
        element_length: Length for random sequence if no start_sequence (default: 200)
        cargo_seq: Optional cargo sequence for predictions
        early_stopping_patience: Rounds without improvement before stopping
        min_improvement: Minimum improvement threshold
        verbose: Print progress during optimization
        output_csv: Optional path to save optimization history

    Returns:
        Dict with:
            - best_sequence: Optimized DNA sequence
            - best_score: Final similarity-weighted specificity score
            - start_score: Initial score
            - improvement: Score improvement
            - num_iterations: Number of iterations run
            - target_mean: Mean activity in target cell types
            - background_mean: Unweighted mean activity in background
            - weighted_background_mean: Similarity-weighted background mean
            - converged: Whether optimization converged early
            - similarity_weights: Dict of celltype -> weight used
            - history: Per-round optimization data

    Example:
        >>> result = similarity_optimize(
        ...     target_celltype="myotome",
        ...     timepoint="16hpf",
        ...     similarity_power=2.0,
        ...     max_iterations=50
        ... )
        >>> print(f"Score: {result['best_score']:.4f}")
    """
    max_iterations = clamp_opt_iterations(max_iterations)
    from agenticcre.sdk.tools.decima_tools import (
        get_tools_instance,
        generate_random_sequence
    )

    # Get Decima tools
    tools = get_tools_instance()

    # Generate random sequence if not provided
    if start_sequence is None:
        start_sequence = generate_random_sequence(element_length)
        if verbose:
            print(f"Generated random starting sequence: {len(start_sequence)} bp")

    # Filter tasks by celltype
    target_tasks, background_tasks = tools.filter_celltypes(target_celltype, timepoint)

    if len(target_tasks) == 0:
        return {
            "error": f"No tasks found for {target_celltype} at {timepoint}",
            "best_sequence": start_sequence,
            "best_score": 0.0,
        }

    target_indices = target_tasks.index.tolist()
    background_indices = background_tasks.index.tolist()

    # Load similarity data and create loss function
    try:
        from agenticcre.design.similarity_weighted_loss import SimilarityWeightedLoss

        similarity_matrix, task_to_celltype = _load_similarity_data()

        loss_fn = SimilarityWeightedLoss(
            target_task_indices=target_indices,
            offtarget_task_indices=background_indices,
            similarity_matrix=similarity_matrix,
            task_to_celltype=task_to_celltype,
            lambda_offtarget=lambda_offtarget,
            similarity_power=similarity_power,
        )

        if verbose:
            print(f"Created SimilarityWeightedLoss (power={similarity_power}, lambda={lambda_offtarget})")

    except FileNotFoundError as e:
        return {
            "error": f"Missing similarity data: {str(e)}",
            "best_sequence": start_sequence,
            "best_score": 0.0,
            "suggestion": "Run scripts to generate similarity matrix and task mapping",
        }

    # Get initial predictions and score
    current_sequence = start_sequence
    predictions = tools.predict_activity(current_sequence, cargo_seq)
    best_score = loss_fn(predictions)
    best_sequence = current_sequence
    start_score = best_score

    # Track history
    history = []
    rounds_without_improvement = 0

    # Auto-generate output_csv path if not provided
    if output_csv is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_csv = (
            # Both fields may be a list. A raw f-string put the Python
            # repr -- brackets, quotes, a space -- into the path.
            "optimization_history_similarity_"
            f"{_fs_token(target_celltype, fallback='target')}_"
            f"{_fs_token(timepoint, fallback='allstages')}_"
            f"{timestamp}.csv"
        )

    if verbose:
        print(f"Starting similarity-weighted optimization")
        print(f"  History will be saved to: {output_csv}")
        print(f"  Target: {target_celltype} at {timepoint}")
        print(f"  Initial score: {start_score:.4f}")
        print(f"  Target tasks: {len(target_indices)}, Background tasks: {len(background_indices)}")

    # Optimization loop
    for iteration in range(max_iterations):
        improved_this_round = False

        # Try each position
        for pos in range(len(current_sequence)):
            original_base = current_sequence[pos]

            # Try each alternative base
            for new_base in ['A', 'T', 'G', 'C']:
                if new_base == original_base:
                    continue

                # Create mutant sequence
                mutant = current_sequence[:pos] + new_base + current_sequence[pos+1:]

                # Evaluate
                mutant_predictions = tools.predict_activity(mutant, cargo_seq)
                mutant_score = loss_fn(mutant_predictions)

                # Check if better
                if mutant_score > best_score + min_improvement:
                    best_score = mutant_score
                    best_sequence = mutant
                    current_sequence = mutant
                    improved_this_round = True
                    break

            if improved_this_round:
                break

        # Record history
        final_pred = tools.predict_activity(current_sequence, cargo_seq)
        target_mean = float(final_pred[target_indices].mean())
        bg_mean = float(final_pred[background_indices].mean())

        history.append({
            "iteration": iteration + 1,
            "score": best_score,
            "target_mean": target_mean,
            "background_mean": bg_mean,
            "improved": improved_this_round,
        })

        if verbose and (iteration + 1) % 10 == 0:
            print(f"  Iteration {iteration + 1}: score={best_score:.4f}, improved={improved_this_round}")

        # Early stopping
        if not improved_this_round:
            rounds_without_improvement += 1
            if rounds_without_improvement >= early_stopping_patience:
                if verbose:
                    print(f"  Early stopping at iteration {iteration + 1}")
                break
        else:
            rounds_without_improvement = 0

    # Compute final metrics
    final_pred = tools.predict_activity(best_sequence, cargo_seq)
    final_target_mean = float(final_pred[target_indices].mean())
    final_bg_mean = float(final_pred[background_indices].mean())

    # Compute weighted background mean
    weighted_bg_sum = sum(
        loss_fn.offtarget_weights[i] * final_pred[background_indices[i]]
        for i in range(len(background_indices))
    )
    weighted_bg_mean = weighted_bg_sum / loss_fn.offtarget_weights.sum()

    # Get similarity weights as dict
    similarity_weights = {}
    for i, bg_idx in enumerate(background_indices):
        if bg_idx in task_to_celltype:
            ct = task_to_celltype[bg_idx]["celltype"]
            similarity_weights[ct] = float(loss_fn.offtarget_weights[i])

    # Save history to CSV
    if output_csv:
        pd.DataFrame(history).to_csv(output_csv, index=False)
        if verbose:
            print(f"  Optimization history saved to: {output_csv}")

    return {
        "best_sequence": best_sequence,
        "best_score": float(best_score),
        "start_score": float(start_score),
        "improvement": float(best_score - start_score),
        "num_iterations": len(history),
        "target_mean": float(final_target_mean),
        "background_mean": float(final_bg_mean),
        "weighted_background_mean": float(weighted_bg_mean),
        "converged": len(history) < max_iterations,
        "target_celltype": target_celltype,
        "timepoint": timepoint,
        "similarity_power": similarity_power,
        "lambda_offtarget": lambda_offtarget,
        "similarity_weights": similarity_weights,
        "n_target_tasks": len(target_indices),
        "n_background_tasks": len(background_indices),
        "history": history if len(history) <= 200 else history[::max(1, len(history)//200)],
        "output_csv": output_csv,  # Path where history was saved
    }


# =============================================================================
# TOOL SCHEMAS FOR ANTHROPIC API
# =============================================================================

SIMILARITY_OPTIMIZE_TOOL_SCHEMAS = [
    {
        "name": "similarity_optimize",
        "description": (
            "Optimize a DNA sequence for cell-type specificity using ISM with "
            "similarity-weighted loss. This weights off-target penalties by cell-type "
            "dissimilarity - brain (very dissimilar to myotome) is penalized more than "
            "somite (similar to myotome). Use similarity_power to control weighting strength."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "target_celltype": {
                    "type": "string",
                    "description": "Target cell type to optimize for (e.g., 'myotome')"
                },
                "start_sequence": {
                    "type": "string",
                    "description": "Starting DNA sequence. If not provided, generates random sequence."
                },
                "timepoint": {
                    "type": "string",
                    "description": "Developmental timepoint (e.g., '16hpf')",
                    "default": "16hpf"
                },
                "similarity_power": {
                    "type": "number",
                    "description": "Exponent for dissimilarity weighting. Higher values penalize dissimilar cell types more.",
                    "default": 2.0
                },
                "lambda_offtarget": {
                    "type": "number",
                    "description": "Weight for off-target penalty term",
                    "default": 1.0
                },
                "max_iterations": {
                    "type": "integer",
                    "description": "Maximum optimization rounds",
                    "default": 100
                },
                "element_length": {
                    "type": "integer",
                    "description": "Length for random sequence if no start_sequence",
                    "default": 200
                },
                "output_csv": {
                    "type": "string",
                    "description": "Path to save optimization history CSV with per-iteration scores. If not provided, auto-generates filename."
                }
            },
            "required": ["target_celltype"]
        }
    },
    {
        "name": "get_similarity_weights",
        "description": (
            "Get similarity-based penalty weights for off-target cell types. "
            "Shows how each cell type would be weighted in the similarity-weighted loss. "
            "Useful for understanding which cell types are considered most/least similar to target."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "target_celltype": {
                    "type": "string",
                    "description": "Target cell type name"
                },
                "timepoint": {
                    "type": "string",
                    "description": "Developmental timepoint",
                    "default": "16hpf"
                },
                "similarity_power": {
                    "type": "number",
                    "description": "Exponent for dissimilarity weighting",
                    "default": 2.0
                }
            },
            "required": ["target_celltype"]
        }
    }
]


# =============================================================================
# TOOL DISPATCHER
# =============================================================================

SIMILARITY_OPTIMIZE_TOOL_FUNCTIONS = {
    "similarity_optimize": similarity_optimize,
    "get_similarity_weights": get_similarity_weights,
}


def handle_similarity_optimize_tool_call(
    tool_name: str,
    tool_input: Dict[str, Any]
) -> Dict[str, Any]:
    """Dispatch a similarity optimization tool call."""
    if tool_name not in SIMILARITY_OPTIMIZE_TOOL_FUNCTIONS:
        raise ValueError(
            f"Unknown tool: {tool_name}. "
            f"Available: {list(SIMILARITY_OPTIMIZE_TOOL_FUNCTIONS.keys())}"
        )

    try:
        return SIMILARITY_OPTIMIZE_TOOL_FUNCTIONS[tool_name](**tool_input)
    except Exception as e:
        return {
            "error": str(e),
            "tool_name": tool_name,
            "tool_input": tool_input,
        }
